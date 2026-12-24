"""政策/资讯接口测试：列表筛选、分页、详情、已读标记与不存在错误码。"""

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.http.error_codes import DECISION_INFO_NOT_FOUND
from app.modules.decision.models import CollectBaseItem

pytestmark = pytest.mark.asyncio

BASE = "/api/admin/decision"
NOW = datetime.now(UTC)

Seed = Callable[..., Awaitable[None]]


def _info(
    *,
    title: str,
    info_type: str,
    url: str,
    days_ago: int,
    is_read: bool = False,
    first_seen_days_ago: int | None = None,
) -> CollectBaseItem:
    published = NOW - timedelta(days=days_ago)
    return CollectBaseItem(
        subtask_id="1007000000000000001",
        fingerprint=f"fp-{title}",
        info_type=info_type,
        is_read=is_read,
        title=title,
        author=None,
        published_at=published,
        summary=f"{title} 摘要",
        source_url=url,
        first_seen_at=NOW - timedelta(days=first_seen_days_ago or days_ago),
        last_seen_at=NOW,
    )


@pytest.fixture
def seed_infos(session_factory: async_sessionmaker[AsyncSession]) -> Seed:
    """向测试内存库预置基底行（短会话，写完即提交，不与请求会话叠加）。"""

    async def _seed(rows: list[CollectBaseItem]) -> None:
        async with session_factory() as session:
            session.add_all(rows)
            await session.commit()

    return _seed


async def _seed_default(seed_infos: Seed) -> None:
    await seed_infos(
        [
            _info(
                title="关于苹果种植补贴的通知",
                info_type="policy",
                url="http://nynct.gxzf.gov.cn/a.shtml",
                days_ago=1,
            ),
            _info(
                title="红富士产地价连续上行",
                info_type="news",
                url="http://news.example.com/b",
                days_ago=2,
                is_read=True,
            ),
            _info(
                title="农机购置补贴实施办法",
                info_type="policy",
                url="http://nynct.gxzf.gov.cn/c.shtml",
                days_ago=3,
                is_read=True,
            ),
            _info(
                title="霜冻蓝色预警",
                info_type="alarm",
                url="http://weather.example.com/d",
                days_ago=4,
            ),
            # 超出默认 90 天窗口：默认列表不可见，days=365 可见
            _info(
                title="往年旧政策",
                info_type="policy",
                url="http://nynct.gxzf.gov.cn/old.shtml",
                days_ago=200,
            ),
        ]
    )


async def test_list_defaults_to_window_and_paginates(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    seed_infos: Seed,
) -> None:
    await _seed_default(seed_infos)

    response = await client.get(f"{BASE}/infos?page=1&page_size=2", headers=admin_headers)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] == 4  # 200 天前的旧政策被默认 90 天窗口挡掉
    assert data["page"] == 1
    assert data["page_size"] == 2
    titles = [row["title"] for row in data["list"]]
    assert titles == ["关于苹果种植补贴的通知", "红富士产地价连续上行"]

    wide = await client.get(f"{BASE}/infos?days=365", headers=admin_headers)
    assert wide.json()["data"]["total"] == 5


async def test_list_filters_by_type_keyword_and_unread(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    seed_infos: Seed,
) -> None:
    await _seed_default(seed_infos)

    by_type = await client.get(f"{BASE}/infos?info_type=policy", headers=admin_headers)
    assert by_type.json()["data"]["total"] == 2
    assert {row["info_type"] for row in by_type.json()["data"]["list"]} == {"policy"}

    by_keyword = await client.get(f"{BASE}/infos?keyword=补贴", headers=admin_headers)
    assert by_keyword.json()["data"]["total"] == 2

    unread = await client.get(f"{BASE}/infos?unread_only=true", headers=admin_headers)
    assert {row["title"] for row in unread.json()["data"]["list"]} == {
        "关于苹果种植补贴的通知",
        "霜冻蓝色预警",
    }


async def test_detail_hides_internal_fields(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    seed_infos: Seed,
) -> None:
    await seed_infos(
        [
            _info(
                title="关于苹果种植补贴的通知",
                info_type="policy",
                url="http://nynct.gxzf.gov.cn/a.shtml",
                days_ago=1,
            )
        ]
    )
    listed = await client.get(f"{BASE}/infos", headers=admin_headers)
    info_id = listed.json()["data"]["list"][0]["id"]

    response = await client.get(f"{BASE}/infos/{info_id}", headers=admin_headers)

    data = response.json()["data"]
    assert data["title"] == "关于苹果种植补贴的通知"
    assert data["source_url"] == "http://nynct.gxzf.gov.cn/a.shtml"
    # 列表/详情只给业务投影，指纹与子任务等内部字段不外泄
    assert "fingerprint" not in data
    assert "subtask_id" not in data


async def test_mark_read_toggles_and_persists(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    seed_infos: Seed,
) -> None:
    await seed_infos(
        [
            _info(
                title="霜冻蓝色预警",
                info_type="alarm",
                url="http://weather.example.com/d",
                days_ago=4,
            )
        ]
    )
    info_id = (await client.get(f"{BASE}/infos", headers=admin_headers)).json()["data"]["list"][0][
        "id"
    ]

    marked = await client.post(f"{BASE}/infos/{info_id}/read", headers=admin_headers)
    assert marked.json()["success"] is True
    assert marked.json()["data"]["is_read"] is True

    reread = await client.get(f"{BASE}/infos/{info_id}", headers=admin_headers)
    assert reread.json()["data"]["is_read"] is True

    unmarked = await client.post(
        f"{BASE}/infos/{info_id}/read?read=false", headers=admin_headers
    )
    assert unmarked.json()["data"]["is_read"] is False


async def test_unknown_info_returns_2008(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
) -> None:
    for response in (
        await client.get(f"{BASE}/infos/not-exists", headers=admin_headers),
        await client.post(f"{BASE}/infos/not-exists/read", headers=admin_headers),
    ):
        assert response.status_code == 200
        assert response.json()["code"] == DECISION_INFO_NOT_FOUND
        assert response.json()["success"] is False


async def test_viewer_cannot_mark_read(
    client: httpx.AsyncClient,
    viewer_headers: dict[str, str],
) -> None:
    response = await client.post(f"{BASE}/infos/whatever/read", headers=viewer_headers)

    assert response.status_code == 403
