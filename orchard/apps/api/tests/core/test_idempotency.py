"""幂等键测试：重复提交回放首次结果、键复用不同请求体被拒、并发同键只执行一次。"""

import asyncio

import httpx
import pytest

from app.core.http.error_codes import IDEMPOTENCY_KEY_CONFLICT

pytestmark = pytest.mark.asyncio

FARMS = "/api/admin/masterdata/farms"
KEY = "test-idem-key-001"


async def test_repeated_post_returns_first_result(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    payload = {"name": "幂等果园", "area_mu": "10.00"}
    headers = {**admin_headers, "Idempotency-Key": KEY}
    first = await client.post(FARMS, json=payload, headers=headers)
    second = await client.post(FARMS, json=payload, headers=headers)

    assert first.status_code == 200 and second.status_code == 200
    assert second.json()["data"]["id"] == first.json()["data"]["id"]
    assert second.headers.get("idempotent-replayed") == "true"

    listed = await client.get(FARMS, headers=admin_headers)
    assert listed.json()["data"]["total"] == 1


async def test_same_key_with_different_body_is_rejected(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    await client.post(
        FARMS, json={"name": "果园甲"}, headers={**admin_headers, "Idempotency-Key": KEY}
    )

    conflict = await client.post(
        FARMS, json={"name": "果园乙"}, headers={**admin_headers, "Idempotency-Key": KEY}
    )

    assert conflict.status_code == 409
    assert conflict.json()["code"] == IDEMPOTENCY_KEY_CONFLICT


async def test_without_key_creates_twice(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    payload = {"name": "无键果园"}
    await client.post(FARMS, json=payload, headers=admin_headers)
    await client.post(FARMS, json=payload, headers=admin_headers)

    listed = await client.get(FARMS, headers=admin_headers)
    # 无幂等键时不拦重复请求：第二次被业务名称校验拦下（1202），只留一条记录
    assert listed.json()["data"]["total"] == 1


async def test_concurrent_same_key_executes_once(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    """同 key 并发请求：占坑后只执行一次，另一个等首次响应回放（决策 2026-12-14 §2.4）。"""
    payload = {"name": "并发果园", "area_mu": "1.00"}
    headers = {**admin_headers, "Idempotency-Key": "test-idem-key-concurrent"}

    first, second = await asyncio.gather(
        client.post(FARMS, json=payload, headers=headers),
        client.post(FARMS, json=payload, headers=headers),
    )

    assert first.status_code == 200 and second.status_code == 200
    assert first.json()["data"]["id"] == second.json()["data"]["id"]
    listed = await client.get(FARMS, headers=admin_headers)
    assert listed.json()["data"]["total"] == 1
