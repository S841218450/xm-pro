"""创建流程重构第一/二步接口：业务基调、意图换参、试采、规则 CRUD、工作台聚合。"""

from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.http.error_codes import (
    COLLECT_PARAM_INVALID,
    DECISION_COLLECT_DISABLED,
    DECISION_COOLDOWN_ACTIVE,
)
from app.core.utils import utc_now
from app.main import app
from app.modules.decision import service as decision_service
from app.modules.decision.cooldown import InMemoryCooldownStore, get_cooldown_store
from app.modules.decision.filters import apply_user_rules
from app.modules.decision.pipeline import ParsedItem
from app.modules.system.models import JobRun

pytestmark = pytest.mark.asyncio
BASE = "/api/admin/decision"


class _FakeFetcher:
    def __init__(self, html: str = "<html>ok</html>") -> None:
        self.html = html
        self.urls: list[str] = []

    async def fetch(self, target) -> str:  # noqa: ANN001 - 协议桩
        self.urls.append(target.url)
        return self.html


class _FakeParser:
    def __init__(self, items: list[ParsedItem]) -> None:
        self.items = items

    async def parse(self, *, parser_key: str, html: str, url: str) -> list[ParsedItem]:
        return list(self.items)


def _cooldown() -> InMemoryCooldownStore:
    store = app.dependency_overrides[get_cooldown_store]()
    assert isinstance(store, InMemoryCooldownStore)
    return store


async def test_collector_catalog_carries_target_kind(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    response = await client.get(f"{BASE}/collectors", headers=admin_headers)
    items = response.json()["data"]
    by_code = {item["code"]: item for item in items}
    assert by_code["hui_nong"]["target_kind"] == "produce_price"
    assert by_code["hui_nong"]["target_kind_label"] == "产地价格"
    assert by_code["fert_news"]["target_kind"] == "agri_input"
    assert by_code["gx_gov"]["target_kind"] == "policy"
    assert by_code["caas_news"]["target_kind"] == "news"
    assert by_code["weather_alarm"]["target_kind"] == "weather"
    kinds = (await client.get(f"{BASE}/collectors/target-kinds", headers=admin_headers)).json()
    values = [item["value"] for item in kinds["data"]]
    assert values == [
        "produce_price",
        "agri_input",
        "policy",
        "news",
        "weather",
        "knowledge",
    ]


async def test_param_draft_hui_nong_without_url_guides_manual(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    response = await client.post(
        f"{BASE}/collectors/hui_nong/param-draft",
        json={"target_intent": {"products": ["砂糖橘"], "origins": ["广西"]}},
        headers=admin_headers,
    )
    data = response.json()["data"]
    assert data["has_builder"] is True
    assert data["keywords"] == ["砂糖橘", "广西"]
    assert data["params"]["list_urls"] == ["https://www.cnhnb.com/hangqing/cdlist-0-0-0-0-0-1/"]
    assert data["manual_hint"] and "cnhnb.com" in data["manual_hint"]


async def test_param_draft_hui_nong_accepts_pasted_list_url(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    url = "https://www.cnhnb.com/hangqing/cdlist-0-0-12-0-0-1/"
    response = await client.post(
        f"{BASE}/collectors/hui_nong/param-draft",
        json={"target_intent": {"products": ["砂糖橘"], "listUrls": [url]}},
        headers=admin_headers,
    )
    data = response.json()["data"]
    assert data["params"]["list_urls"] == [url]
    assert data["manual_hint"] is None


async def test_param_draft_hui_nong_rejects_other_domain(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    response = await client.post(
        f"{BASE}/collectors/hui_nong/param-draft",
        json={"target_intent": {"listUrls": ["https://example.com/hangqing/cdlist-1/"]}},
        headers=admin_headers,
    )
    body = response.json()
    assert body["success"] is False
    assert body["code"] == COLLECT_PARAM_INVALID


async def test_param_draft_weather_uses_districts_as_keywords(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    response = await client.post(
        f"{BASE}/collectors/weather_alarm/param-draft",
        json={"target_intent": {"weatherDistricts": ["青秀区", "兴宁区"]}},
        headers=admin_headers,
    )
    data = response.json()["data"]
    assert data["keywords"] == ["青秀区", "兴宁区"]
    assert "全国" in data["note"]


async def test_param_draft_generic_collector_has_no_builder(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    response = await client.post(
        f"{BASE}/collectors/gx_gov/param-draft",
        json={"target_intent": {"policyLevel": "广西", "policyTopics": ["补贴"]}},
        headers=admin_headers,
    )
    data = response.json()["data"]
    assert data["has_builder"] is False
    assert data["params"] == {}
    assert data["keywords"] == ["广西", "补贴"]


async def test_plan_persists_target_kind_and_intent(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    payload = {
        "name": "意图落库校验",
        "mode": "backfill",
        "target_kind": "weather",
        "target_intent": {"weatherDistricts": ["青秀区"]},
        "subtasks": [
            {
                "collector_code": "weather_alarm",
                "keywords": ["青秀区"],
                "fields": ["region", "alarm_type", "published_at", "detail_url"],
            }
        ],
    }
    created = await client.post(f"{BASE}/plans", json=payload, headers=admin_headers)
    plan_id = created.json()["data"]["id"]
    detail = (await client.get(f"{BASE}/plans/{plan_id}", headers=admin_headers)).json()["data"]
    assert detail["target_kind"] == "weather"
    assert detail["target_intent"] == {"weatherDistricts": ["青秀区"]}


async def test_probe_limits_items_and_marks_keyword_hits(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    items = [
        ParsedItem(
            source_url=f"https://www.cnhnb.com/hangqing/{index}",
            title=f"砂糖橘 产地价 第{index}条" if index % 2 == 0 else "沃柑 行情",
            extra={"region": "南宁", "variety": "砂糖橘", "price": "2.5"},
        )
        for index in range(12)
    ]
    fetcher = _FakeFetcher()
    monkeypatch.setattr(decision_service.probe, "HttpxFetcher", lambda: fetcher)
    monkeypatch.setattr(decision_service.probe, "NodeParser", lambda: _FakeParser(items))

    response = await client.post(
        f"{BASE}/collectors/hui_nong/probe",
        json={"keywords": ["砂糖橘"]},
        headers=admin_headers,
    )
    data = response.json()["data"]
    assert data["parsed"] == 12
    assert data["returned"] == 10
    assert data["truncated"] is True
    assert fetcher.urls == ["https://www.cnhnb.com/hangqing/cdlist-0-0-0-0-0-1/"]
    matched = [item["matched"] for item in data["items"]]
    assert matched[0] is True and matched[1] is False
    assert data["items"][0]["extra"]["variety"] == "砂糖橘"


async def test_probe_blocked_while_cooldown_active(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = _cooldown()
    await store.set("hui_nong", 1800)
    monkeypatch.setattr(decision_service.probe, "HttpxFetcher", lambda: _FakeFetcher())

    response = await client.post(
        f"{BASE}/collectors/hui_nong/probe", json={}, headers=admin_headers
    )
    body = response.json()
    assert body["success"] is False
    assert body["code"] == DECISION_COOLDOWN_ACTIVE
    assert "剩余" in body["msg"]


async def test_probe_blocked_when_collect_switched_off(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    await client.put(
        f"{BASE}/monitor/switches",
        json={"enabled": False, "disabled_collectors": []},
        headers=admin_headers,
    )
    try:
        response = await client.post(
            f"{BASE}/collectors/hui_nong/probe", json={}, headers=admin_headers
        )
        body = response.json()
        assert body["success"] is False
        assert body["code"] == DECISION_COLLECT_DISABLED
    finally:
        await client.put(
            f"{BASE}/monitor/switches",
            json={"enabled": True, "disabled_collectors": []},
            headers=admin_headers,
        )


async def test_rule_crud_versioning_and_test_match(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    created = await client.post(
        f"{BASE}/rules",
        json={"name": "排除广告", "rule_code": "keyword_exclude", "words": ["促销"]},
        headers=admin_headers,
    )
    rule = created.json()["data"]
    assert rule["version"] == 1 and rule["words"] == ["促销"]

    updated = await client.put(
        f"{BASE}/rules/{rule['id']}",
        json={"words": ["促销", "团购"]},
        headers=admin_headers,
    )
    assert updated.json()["data"]["version"] == 2

    hit = (
        await client.post(
            f"{BASE}/rules/test-match",
            json={"title": "这是一条农机团购活动的通知公告"},
            headers=admin_headers,
        )
    ).json()["data"]
    assert hit["filtered"] is True
    assert hit["tag"] == "keyword_exclude@2"

    await client.delete(f"{BASE}/rules/{rule['id']}", headers=admin_headers)
    after = (
        await client.post(
            f"{BASE}/rules/test-match",
            json={"title": "这是一条农机团购活动的通知公告"},
            headers=admin_headers,
        )
    ).json()["data"]
    assert after["filtered"] is False

    listed = (await client.get(f"{BASE}/rules", headers=admin_headers)).json()["data"]
    assert listed["total"] == 1 and listed["list"][0]["enabled"] is False


async def test_user_rule_filters_and_tags_version() -> None:
    rules = [("keyword_include", ("砂糖橘", "沃柑"), 3)]
    hit = apply_user_rules(title="今日香蕉行情", summary=None, rules=rules)
    assert hit.filtered and hit.tag == "keyword_include@3"
    passed = apply_user_rules(title="砂糖橘产地价", summary=None, rules=rules)
    assert not passed.filtered


async def test_workbench_funnel_and_alerts_aggregate(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    now = utc_now()
    async with session_factory() as session:
        for index, stats in enumerate(
            [
                {"fetched": 20, "new": 8, "duplicate": 2, "filtered": 5, "persisted": 8},
                {"fetched": 10, "new": 3, "duplicate": 1, "filtered": 2, "persisted": 3},
            ]
        ):
            session.add(
                JobRun(
                    type="collect",
                    status="succeeded",
                    payload={},
                    stats=stats,
                    scope_key="hui_nong",
                    dedupe_key=f"wb-{index}",
                    run_after=now,
                    finished_at=now,
                )
            )
        session.add(
            JobRun(
                type="collect",
                status="failed",
                payload={},
                error="解析器报错: selector missing",
                scope_key="caas_news",
                dedupe_key="wb-failed",
                run_after=now,
                finished_at=now,
            )
        )
        await session.commit()

    funnel = (await client.get(f"{BASE}/workbench/funnel?days=7", headers=admin_headers)).json()
    layers = {layer["key"]: layer for layer in funnel["data"]["layers"]}
    assert layers["raw"]["count"] == 30
    assert layers["passed"]["count"] == 20
    assert layers["passed"]["drop_filtered"] == 7
    assert layers["passed"]["drop_duplicated"] == 3
    assert layers["persisted"]["count"] == 11

    await _cooldown().set("hui_nong", 1200)
    alerts = (await client.get(f"{BASE}/workbench/alerts", headers=admin_headers)).json()["data"]
    kinds = [item["kind"] for item in alerts["items"]]
    assert "cooldown" in kinds
    assert "failed" in kinds
    failed = next(item for item in alerts["items"] if item["kind"] == "failed")
    assert "解析器报错" in failed["message"]


async def test_reap_writes_timeline_event(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    from app.modules.decision import repo
    from app.modules.system import queue

    now = datetime.now(UTC)
    async with session_factory() as session:
        run = await queue.enqueue(
            session, type_="collect", payload={}, scope_key="gx_gov", dedupe_key="reap-test"
        )
        run.status = "running"
        run.lease_expires_at = now - timedelta(seconds=5)
        await session.flush()
        count = await queue.reap(session, now=now)
        assert count == 1
        events = await repo.list_events(session, run.id)
        assert [event.stage for event in events][-1] == "reap"


async def test_login_hold_blocks_trigger_allows_probe_and_can_be_released(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """登录失效 hold：持久、拦手动触发、放行 probe、释放接口幂等。"""
    from app.modules.decision.ops import settings as collect_settings

    async with session_factory() as session:
        await collect_settings.add_login_hold(session, "hui_nong", "blocked_login")
        await session.commit()

    overview = (
        await client.get(f"{BASE}/monitor/overview", headers=admin_headers)
    ).json()["data"]
    assert {"collector_code": "hui_nong", "failure_kind": "blocked_login"} in overview[
        "login_holds"
    ]

    triggered = await client.post(f"{BASE}/monitor/trigger/hui_nong", headers=admin_headers)
    assert triggered.json()["data"]["skipped"] == ["hui_nong"]

    monkeypatch.setattr(decision_service.probe, "HttpxFetcher", lambda: _FakeFetcher())
    monkeypatch.setattr(decision_service.probe, "NodeParser", lambda: _FakeParser([]))
    probed = await client.post(
        f"{BASE}/collectors/hui_nong/probe", json={"keywords": ["砂糖橘"]}, headers=admin_headers
    )
    assert probed.json()["success"] is True

    first = await client.post(
        f"{BASE}/collectors/hui_nong/login-hold/release", headers=admin_headers
    )
    assert first.json()["data"] == {"collector_code": "hui_nong", "released": True}
    again = await client.post(
        f"{BASE}/collectors/hui_nong/login-hold/release", headers=admin_headers
    )
    assert again.json()["data"] == {"collector_code": "hui_nong", "released": False}

    after = (
        await client.get(f"{BASE}/monitor/overview", headers=admin_headers)
    ).json()["data"]
    assert after["login_holds"] == []


async def test_probe_runs_sign_hook_before_fetch(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """probe 与 pipeline 共用 prepare_target：签名采集器试采不会漏签。"""
    from dataclasses import replace

    from app.modules.decision.collectors import FetchTarget, get_collector

    seen: dict[str, object] = {}

    async def _signer(target, fetcher):  # noqa: ANN001 - 测试桩
        seen["signed"] = True
        return replace(target, headers={**target.headers, "X-Sign": "1"})

    class _SignImpl:
        spec = get_collector("hui_nong")

        async def build_targets(self, *, keyword, page_cursor, params):  # noqa: ANN001
            return [FetchTarget(url="http://x/list", sign=_signer)]

    class _RecordingFetcher(_FakeFetcher):
        async def fetch(self, target) -> str:  # noqa: ANN001
            seen["header"] = target.headers.get("X-Sign")
            return await super().fetch(target)

    monkeypatch.setattr(decision_service.probe, "get_collector_impl", lambda code: _SignImpl())
    monkeypatch.setattr(decision_service.probe, "HttpxFetcher", lambda: _RecordingFetcher())
    monkeypatch.setattr(decision_service.probe, "NodeParser", lambda: _FakeParser([]))

    response = await client.post(
        f"{BASE}/collectors/hui_nong/probe", json={"keywords": ["砂糖橘"]}, headers=admin_headers
    )

    assert response.json()["success"] is True
    assert seen == {"signed": True, "header": "1"}
