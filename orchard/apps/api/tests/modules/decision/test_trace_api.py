"""执行追溯接口测试：关键词进度、原始行、过滤统计、失败快照预览。"""

from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.files import save_text
from app.core.http.error_codes import (
    DECISION_ASSET_NOT_FOUND,
    DECISION_RAW_NOT_FOUND,
    DECISION_RUN_NOT_FOUND,
)
from app.modules.decision.cooldown import InMemoryCooldownStore
from app.modules.decision.execution.http_fetcher import FetchBlocked
from app.modules.decision.jobs import CollectDeps, _handle_blocked
from app.modules.decision.models import CollectKeyword, CollectRawItem, CollectSubtask
from app.modules.system import queue
from app.modules.system.models import FileAsset, JobEvent, JobRun

pytestmark = pytest.mark.asyncio

BASE = "/api/admin/decision"
NOW = datetime.now(UTC)


async def _seed(factory: async_sessionmaker[AsyncSession]) -> tuple[str, list[str]]:
    async with factory() as session:
        run = await queue.enqueue(session, type_="collect", payload={}, scope_key="gx_gov")
        session.add(
            CollectKeyword(
                run_id=run.id,
                subtask_id="1007000000000000001",
                keyword="*",
                seq=0,
                status="succeeded",
                page_cursor="3",
                pages_fetched=2,
                fetched_count=2,
            )
        )
        rows = [
            CollectRawItem(
                run_id=run.id,
                keyword_id=None,
                subtask_id="1007000000000000001",
                source_url="http://nynct.gxzf.gov.cn/a.shtml",
                payload={"title": "关于苹果补贴的通知", "summary": "摘要 A"},
                fingerprint="fp-a",
                fingerprint_algo="v1",
                fetched_at=NOW,
                filtered_by=None,
            ),
            CollectRawItem(
                run_id=run.id,
                keyword_id=None,
                subtask_id="1007000000000000001",
                source_url="http://nynct.gxzf.gov.cn/b.shtml",
                payload={"title": "网站地图", "summary": None},
                fingerprint="fp-b",
                fingerprint_algo="v1",
                fetched_at=NOW,
                filtered_by="noise@1",
            ),
        ]
        session.add_all(rows)
        await session.commit()
        return run.id, [row.id for row in rows]


async def test_run_keywords_and_filters(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    run_id, _raw_ids = await _seed(session_factory)

    keywords = await client.get(f"{BASE}/runs/{run_id}/keywords", headers=admin_headers)
    assert keywords.status_code == 200
    rows = keywords.json()["data"]
    assert len(rows) == 1
    assert rows[0]["keyword"] == "*"
    assert rows[0]["page_cursor"] == "3"
    assert rows[0]["pages_fetched"] == 2
    assert rows[0]["fetched_count"] == 2

    filters = await client.get(f"{BASE}/runs/{run_id}/filters", headers=admin_headers)
    data = filters.json()["data"]
    assert data == {
        "total": 2,
        "filtered": 1,
        "passed": 1,
        "by_rule": [{"tag": "noise@1", "count": 1}],
    }


async def test_run_raw_pagination_and_filter(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    run_id, raw_ids = await _seed(session_factory)

    all_rows = await client.get(
        f"{BASE}/runs/{run_id}/raw?page=1&page_size=10", headers=admin_headers
    )
    data = all_rows.json()["data"]
    assert data["total"] == 2
    titles = {row["title"] for row in data["list"]}
    assert titles == {"关于苹果补贴的通知", "网站地图"}
    assert "payload" not in data["list"][0]  # 列表不带 payload，明细走详情

    filtered = await client.get(
        f"{BASE}/runs/{run_id}/raw?filtered=true", headers=admin_headers
    )
    assert filtered.json()["data"]["total"] == 1

    detail = await client.get(f"{BASE}/raw/{raw_ids[0]}", headers=admin_headers)
    detail_data = detail.json()["data"]
    assert detail_data["payload"]["summary"] == "摘要 A"
    assert detail_data["run_id"] == run_id
    assert detail_data["fingerprint_algo"] == "v1"


async def test_unknown_trace_objects_return_codes(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _run_id, _raw_ids = await _seed(session_factory)

    missing_run = await client.get(f"{BASE}/runs/not-exists/raw", headers=admin_headers)
    assert missing_run.json()["code"] == DECISION_RUN_NOT_FOUND

    missing_raw = await client.get(f"{BASE}/raw/not-exists", headers=admin_headers)
    assert missing_raw.json()["code"] == DECISION_RAW_NOT_FOUND

    missing_asset = await client.get(f"{BASE}/assets/not-exists", headers=admin_headers)
    assert missing_asset.json()["code"] == DECISION_ASSET_NOT_FOUND


async def test_failure_snapshot_preview(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(settings, "asset_dir", str(tmp_path))
    path, size = await save_text("collect_failure/run1/snap.html", "<html>503 拦截页</html>")

    async with session_factory() as session:
        asset = FileAsset(
            kind="collect_failure_html",
            path=path,
            content_type="text/html",
            size_bytes=size,
            ref_type="job_run",
            ref_id="run1",
            meta={"collector_code": "hui_nong"},
        )
        session.add(asset)
        await session.commit()
        asset_id = asset.id

    response = await client.get(f"{BASE}/assets/{asset_id}", headers=admin_headers)
    data = response.json()["data"]
    assert data["kind"] == "collect_failure_html"
    assert data["size_bytes"] == size
    assert data["preview"] == "<html>503 拦截页</html>"
    assert "path" not in data


async def test_blocked_run_saves_failure_snapshot(
    session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """被拒时写快照文件 + file_asset 行，事件 payload 带 asset_id 且补 finish 事件。"""
    monkeypatch.setattr(settings, "asset_dir", str(tmp_path))
    async with session_factory() as session:
        run = await queue.enqueue(session, type_="collect", payload={}, scope_key="hui_nong")
        subtask = CollectSubtask(
            plan_id="9006000000000000001",
            collector_code="hui_nong",
            collector_type="http_list",
            risk_level="medium",
            keywords=[],
            params={},
            fields=["title", "source_url"],
        )
        session.add(subtask)
        await session.flush()
        deps = CollectDeps(
            fetcher=None,  # type: ignore[arg-type]  本用例不执行 pipeline
            parser=None,  # type: ignore[arg-type]
            sleep=None,  # type: ignore[arg-type]
            cooldown=InMemoryCooldownStore(),
        )

        await _handle_blocked(
            session,
            run,
            subtask,
            deps,
            FetchBlocked("503", status=503, body="<html>拦截页</html>"),
        )
        await session.commit()

        asset = (await session.scalars(select(FileAsset))).first()
        assert asset is not None
        assert (tmp_path / asset.path).is_file()

        events = (
            await session.scalars(
                select(JobEvent).where(JobEvent.run_id == run.id).order_by(JobEvent.seq)
            )
        ).all()
        assert [event.stage for event in events] == ["blocked", "finish"]
        assert events[0].payload is not None
        assert events[0].payload.get("asset_id") == asset.id

        stored = await session.get(JobRun, run.id)
        assert stored is not None
        assert stored.status == "failed"


async def test_viewer_cannot_read_trace(
    client: httpx.AsyncClient, viewer_headers: dict[str, str]
) -> None:
    response = await client.get(f"{BASE}/runs/whatever/raw", headers=viewer_headers)
    assert response.status_code == 403


async def test_run_progress_event_cursor(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """C8：轻量 progress + after_seq 事件增量；无新事件时 events 为空。"""
    run_id, _raw_ids = await _seed(session_factory)
    async with session_factory() as session:
        await queue.add_event(session, run_id, "start", "开始")
        await queue.add_event(session, run_id, "fetch_page", "第 1 页")
        await queue.add_event(session, run_id, "finish", "完成")
        await session.commit()

    response = await client.get(
        f"{BASE}/runs/{run_id}/progress?after_seq=1", headers=admin_headers
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert [event["seq"] for event in data["events"]] == [2, 3]
    assert data["last_seq"] == 3
    assert "status" in data and "stats" in data

    tail = await client.get(
        f"{BASE}/runs/{run_id}/progress?after_seq=3", headers=admin_headers
    )
    tail_data = tail.json()["data"]
    assert tail_data["events"] == [] and tail_data["last_seq"] == 3

    missing = await client.get(
        f"{BASE}/runs/not-exists/progress", headers=admin_headers
    )
    assert missing.json()["code"] == DECISION_RUN_NOT_FOUND
