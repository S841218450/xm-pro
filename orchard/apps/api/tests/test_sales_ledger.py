"""销售台账 V1 最小后端测试：记一笔/列表/已收未收 + work_record 金额。

口径（docs/决策/2026-12-17-家庭经营定位-记录本模式与农户看板.md §5）：
- 赚赔只算已收：paid 标记可翻转，列表携带 paid 供聚合求和；
- 数据范围（H5-0）：范围账号列表只回本果园、创建归属强制本果园、
  越权详情/更新/不存在统一 1106；全局账号行为不变；
- 引用校验：果园/客户不存在或已删除 1602；台账不可改账，仅翻转已收。
"""

from dataclasses import dataclass

import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.http.error_codes import (
    SALE_ORDER_NOT_FOUND,
    SALE_REF_NOT_FOUND,
    SCOPE_NOT_FOUND,
)
from app.core.permissions import MASTERDATA_READ, SALES_READ, SALES_WRITE
from app.modules.auth.models import Role, SysUser
from app.modules.auth.security import hash_password
from tests.conftest import TEST_PASSWORD

pytestmark = pytest.mark.asyncio

LOGIN = "/api/admin/auth/login"
FARMS = "/api/admin/masterdata/farms"
CUSTOMERS = "/api/admin/masterdata/customers"
ORDERS = "/api/admin/sales/orders"
RECORDS = "/api/admin/production/work-records"

OCCURRED = "2026-12-18T10:00:00+08:00"


@dataclass
class SalesEnv:
    """预置两个果园 + 台账数据：A=家人账号归属，B=越权探测目标。"""

    farm_a: str
    farm_b: str
    customer_id: str
    order_a_paid: str
    order_a_unpaid: str
    order_b: str
    plot_a: str
    admin: dict[str, str]
    family: dict[str, str]


def _body(resp: httpx.Response) -> dict:
    return resp.json()


@pytest_asyncio.fixture
async def sales_env(
    client: httpx.AsyncClient, session_factory: async_sessionmaker[AsyncSession]
) -> SalesEnv:
    resp = await client.post(LOGIN, json={"username": "admin", "password": TEST_PASSWORD})
    admin = {"Authorization": f"Bearer {_body(resp)['data']['access_token']}"}

    farm_a = _body(await client.post(FARMS, json={"name": "自家果园"}, headers=admin))["data"]["id"]
    farm_b = _body(await client.post(FARMS, json={"name": "邻家果园"}, headers=admin))["data"]["id"]
    customer_id = _body(
        await client.post(CUSTOMERS, json={"name": "陈记果行"}, headers=admin)
    )["data"]["id"]

    order_a_paid = _body(
        await client.post(
            ORDERS,
            json={
                "farm_id": farm_a,
                "category": "红富士",
                "quantity": "1200.000",
                "amount": "5760.00",
                "occurred_at": OCCURRED,
                "paid": True,
                "customer_id": customer_id,
            },
            headers=admin,
        )
    )["data"]["id"]
    order_a_unpaid = _body(
        await client.post(
            ORDERS,
            json={
                "farm_id": farm_a,
                "category": "嘎啦",
                "quantity": "800.000",
                "amount": "2880.00",
                "occurred_at": OCCURRED,
                "paid": False,
            },
            headers=admin,
        )
    )["data"]["id"]
    order_b = _body(
        await client.post(
            ORDERS,
            json={
                "farm_id": farm_b,
                "category": "秦脆",
                "quantity": "500.000",
                "amount": "2000.00",
                "occurred_at": OCCURRED,
                "paid": True,
            },
            headers=admin,
        )
    )["data"]["id"]

    # 地块（work_record 金额用例）
    plots_url = "/api/admin/masterdata/plots"
    plot_a = _body(
        await client.post(plots_url, json={"farm_id": farm_a, "name": "A一号地"}, headers=admin)
    )["data"]["id"]

    # 共机家人账号：绑 farm A，权限 = 主数据读 + 台账读写
    async with session_factory() as session:
        role = Role(
            code="family_sales_test",
            name="家人",
            permissions=[MASTERDATA_READ, SALES_READ, SALES_WRITE],
            is_builtin=False,
        )
        session.add(role)
        await session.flush()
        session.add(
            SysUser(
                username="family_sales_test",
                password_hash=hash_password(TEST_PASSWORD),
                name="家人",
                farm_id=farm_a,
                role_id=role.id,
            )
        )
        await session.commit()

    resp = await client.post(
        LOGIN, json={"username": "family_sales_test", "password": TEST_PASSWORD}
    )
    family = {"Authorization": f"Bearer {_body(resp)['data']['access_token']}"}

    return SalesEnv(
        farm_a=farm_a,
        farm_b=farm_b,
        customer_id=customer_id,
        order_a_paid=order_a_paid,
        order_a_unpaid=order_a_unpaid,
        order_b=order_b,
        plot_a=plot_a,
        admin=admin,
        family=family,
    )


async def test_create_and_list_income_entries(
    client: httpx.AsyncClient, sales_env: SalesEnv
) -> None:
    """记一笔：已收/未收都落库，列表只回表格列并带 paid 供赚赔聚合。"""
    data = _body(await client.get(ORDERS, headers=sales_env.admin))["data"]
    assert data["total"] == 3
    by_id = {row["id"]: row for row in data["list"]}
    assert by_id[sales_env.order_a_paid]["paid"] is True
    assert by_id[sales_env.order_a_paid]["customer_id"] == sales_env.customer_id
    assert by_id[sales_env.order_a_unpaid]["paid"] is False
    # 列表出参不带 farm_id（范围由接口层决定，见数据模型 §4 口径）
    assert "farm_id" not in by_id[sales_env.order_a_paid]


async def test_paid_flip(client: httpx.AsyncClient, sales_env: SalesEnv) -> None:
    """已收/未收可翻转（台账不可改账，V1 唯一更新口）。"""
    resp = await client.put(
        f"{ORDERS}/{sales_env.order_a_unpaid}", json={"paid": True}, headers=sales_env.admin
    )
    assert _body(resp)["data"]["paid"] is True
    assert _body(resp)["data"]["farm_id"] == sales_env.farm_a

    # 再翻回未收（欠款视图口径可回退）
    resp = await client.put(
        f"{ORDERS}/{sales_env.order_a_unpaid}", json={"paid": False}, headers=sales_env.admin
    )
    assert _body(resp)["data"]["paid"] is False


async def test_family_scope_and_forced_farm(
    client: httpx.AsyncClient, sales_env: SalesEnv
) -> None:
    """范围账号：列表只回本果园；创建时传他 farm_id 也强制归属本果园。"""
    data = _body(await client.get(ORDERS, headers=sales_env.family))["data"]
    ids = {row["id"] for row in data["list"]}
    assert ids == {sales_env.order_a_paid, sales_env.order_a_unpaid}

    resp = await client.post(
        ORDERS,
        json={
            "farm_id": sales_env.farm_b,
            "category": "红富士",
            "quantity": "100.000",
            "amount": "500.00",
            "occurred_at": OCCURRED,
        },
        headers=sales_env.family,
    )
    assert _body(resp)["success"] is True
    created = _body(resp)["data"]["id"]

    # 归属校验：详情出参（PUT 翻转响应含 farm_id）必须为本果园
    resp = await client.put(f"{ORDERS}/{created}", json={"paid": True}, headers=sales_env.family)
    assert _body(resp)["data"]["farm_id"] == sales_env.farm_a


async def test_family_cross_farm_forbidden(
    client: httpx.AsyncClient, sales_env: SalesEnv
) -> None:
    """越权：他 farm 台账详情/更新/不存在统一 1106（不泄露存在性）。"""
    resp = await client.put(
        f"{ORDERS}/{sales_env.order_b}", json={"paid": False}, headers=sales_env.family
    )
    assert _body(resp)["code"] == SCOPE_NOT_FOUND

    # 不存在与越权同码：直接探测不存在 id
    resp = await client.put(
        f"{ORDERS}/nonexistent-order", json={"paid": True}, headers=sales_env.family
    )
    assert _body(resp)["code"] == SCOPE_NOT_FOUND


async def test_ref_validation(client: httpx.AsyncClient, sales_env: SalesEnv) -> None:
    """引用校验：全局账号缺 farm_id、果园/客户不存在 → 1602。"""
    headers = sales_env.admin

    resp = await client.post(
        ORDERS,
        json={
            "category": "红富士",
            "quantity": "100.000",
            "amount": "500.00",
            "occurred_at": OCCURRED,
        },
        headers=headers,
    )
    assert _body(resp)["code"] == SALE_REF_NOT_FOUND

    resp = await client.post(
        ORDERS,
        json={
            "farm_id": "nonexistent-farm",
            "category": "红富士",
            "quantity": "100.000",
            "amount": "500.00",
            "occurred_at": OCCURRED,
        },
        headers=headers,
    )
    assert _body(resp)["code"] == SALE_REF_NOT_FOUND

    resp = await client.post(
        ORDERS,
        json={
            "farm_id": sales_env.farm_a,
            "category": "红富士",
            "quantity": "100.000",
            "amount": "500.00",
            "occurred_at": OCCURRED,
            "customer_id": "nonexistent-customer",
        },
        headers=headers,
    )
    assert _body(resp)["code"] == SALE_REF_NOT_FOUND

    # 全局账号视角：不存在 id → 1601（1606 不适用，范围码仅范围账号）
    resp = await client.get(
        f"{ORDERS}?page=1&page_size=10", headers=headers
    )
    assert _body(resp)["success"] is True
    resp = await client.put(
        f"{ORDERS}/nonexistent-order", json={"paid": True}, headers=headers
    )
    assert _body(resp)["code"] == SALE_ORDER_NOT_FOUND


async def test_work_record_amount(
    client: httpx.AsyncClient, sales_env: SalesEnv
) -> None:
    """work_record 金额：带金额落库一致，缺省为 null（进支出聚合口径）。"""
    resp = await client.post(
        RECORDS,
        json={
            "plot_id": sales_env.plot_a,
            "kind": "pesticide",
            "material_name": "石硫合剂",
            "quantity": "8.000",
            "unit": "kg",
            "amount": "96.50",
            "operated_at": OCCURRED,
        },
        headers=sales_env.admin,
    )
    assert _body(resp)["success"] is True
    # Decimal 全链路：出参为字符串定长小数（NUMERIC(12,2)）
    assert _body(resp)["data"]["amount"] == "96.50"

    resp = await client.post(
        RECORDS,
        json={
            "plot_id": sales_env.plot_a,
            "kind": "fertilizer",
            "material_name": "有机肥",
            "quantity": "50.000",
            "unit": "kg",
            "operated_at": OCCURRED,
        },
        headers=sales_env.admin,
    )
    assert _body(resp)["data"]["amount"] is None


async def test_zero_amount_rejected(
    client: httpx.AsyncClient, sales_env: SalesEnv
) -> None:
    """金额/数量必须为正（Decimal gt=0），0 与负数拒绝。"""
    resp = await client.post(
        ORDERS,
        json={
            "farm_id": sales_env.farm_a,
            "category": "红富士",
            "quantity": "100.000",
            "amount": "0.00",
            "occurred_at": OCCURRED,
        },
        headers=sales_env.admin,
    )
    assert _body(resp)["success"] is False
