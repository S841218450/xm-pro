"""人工录入接口测试：行情/政策录入、去重冲突、字段校验与权限。"""

import httpx
import pytest

from app.core.http.error_codes import DECISION_DUPLICATE

pytestmark = pytest.mark.asyncio

BASE = "/api/admin/decision"
SAMPLED_AT = "2026-12-11T09:30:00+08:00"

PRICE = {
    "variety": "红富士",
    "region": "山东烟台",
    "price": "4.82",
    "unit": "元/斤",
    "sample_at": SAMPLED_AT,
    "source_url": "",
}

INFO = {
    "info_type": "policy",
    "title": "关于苹果种植补贴的通知",
    "summary": "补贴范围与申报窗口：本季度内完成申报。",
    "source_url": "http://nynct.gxzf.gov.cn/zwgk/tzgg/t1.shtml",
    "author": "自治区农业农村厅",
    "published_at": "2026-12-10T00:00:00+08:00",
}


async def test_create_manual_price_and_read_back(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    created = await client.post(f"{BASE}/prices", json=PRICE, headers=admin_headers)

    assert created.status_code == 200, created.text
    data = created.json()["data"]
    assert data["source"] == "manual"
    assert data["price"] == "4.82"
    assert data["sample_at"].startswith("2026-12-11T09:30:00")

    varieties = await client.get(f"{BASE}/prices/varieties", headers=admin_headers)
    assert [row["variety"] for row in varieties.json()["data"]] == ["红富士"]

    series = await client.get(
        f"{BASE}/prices/series", params={"variety": "红富士"}, headers=admin_headers
    )
    points = series.json()["data"]["points"]
    assert len(points) == 1
    assert points[0]["price"] == "4.82"


async def test_manual_price_duplicate_returns_2010(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    await client.post(f"{BASE}/prices", json=PRICE, headers=admin_headers)

    duplicate = await client.post(f"{BASE}/prices", json=PRICE, headers=admin_headers)

    assert duplicate.json()["code"] == DECISION_DUPLICATE
    assert duplicate.json()["success"] is False


async def test_manual_price_requires_tz_and_positive_amount(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    naive = await client.post(
        f"{BASE}/prices",
        json={**PRICE, "sample_at": "2026-12-11T09:30:00"},
        headers=admin_headers,
    )
    assert naive.json()["code"] == 1001

    negative = await client.post(
        f"{BASE}/prices", json={**PRICE, "price": "-1"}, headers=admin_headers
    )
    assert negative.json()["code"] == 1001


async def test_create_manual_info_appears_in_list(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    created = await client.post(f"{BASE}/infos", json=INFO, headers=admin_headers)

    assert created.status_code == 200, created.text
    assert created.json()["data"]["info_type"] == "policy"
    assert created.json()["data"]["is_read"] is False

    listed = await client.get(f"{BASE}/infos?info_type=policy", headers=admin_headers)
    rows = listed.json()["data"]["list"]
    assert [row["title"] for row in rows] == [INFO["title"]]
    assert rows[0]["source_url"] == INFO["source_url"]


async def test_manual_info_duplicate_and_readback(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    created = await client.post(f"{BASE}/infos", json=INFO, headers=admin_headers)
    info_id = created.json()["data"]["id"]

    duplicate = await client.post(f"{BASE}/infos", json=INFO, headers=admin_headers)
    assert duplicate.json()["code"] == DECISION_DUPLICATE

    marked = await client.post(f"{BASE}/infos/{info_id}/read", headers=admin_headers)
    assert marked.json()["data"]["is_read"] is True


async def test_viewer_cannot_manual_entry(
    client: httpx.AsyncClient, viewer_headers: dict[str, str]
) -> None:
    price = await client.post(f"{BASE}/prices", json=PRICE, headers=viewer_headers)
    info = await client.post(f"{BASE}/infos", json=INFO, headers=viewer_headers)

    assert price.status_code == 403
    assert info.status_code == 403
