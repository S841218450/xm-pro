"""H5-0 数据范围端到端测试：家人账号果园隔离、越权 1106、操作人名单、登录态。

口径（docs/模块/移动端/03-数据范围与账号-执行计划.md §4）：
- 家人可见性：范围账号查询 = 本果园全量，预置他 farm 数据不可见；
- 越权拦截：对他 farm 资源详情/更新/删除/创建引用一律 1106；
- 操作人合法性：不在名单（不存在/停用）拒绝，合法值落库一致；
- 全局账号（farm_id 空）行为不变，PC 不回归。
"""

from dataclasses import dataclass

import httpx
import jwt as pyjwt
import pytest
import pytest_asyncio
from argon2 import PasswordHasher
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401  注册全部模型
from app.core.config import settings
from app.core.http.error_codes import (
    AUTH_FORBIDDEN,
    PROD_REF_NOT_FOUND,
    PROD_TASK_NOT_FOUND,
    SCOPE_NOT_FOUND,
)
from app.core.permissions import (
    MASTERDATA_READ,
    MASTERDATA_WRITE,
    PRODUCTION_READ,
    PRODUCTION_WRITE,
)
from app.db.base import Base
from app.modules.auth import security
from app.modules.auth.models import Role, SysUser
from app.modules.auth.security import hash_password
from app.modules.auth.seed import FAMILY_USERNAME, seed_family_account, seed_roles
from app.modules.masterdata.models import Farm
from tests.conftest import TEST_PASSWORD

pytestmark = pytest.mark.asyncio

LOGIN = "/api/admin/auth/login"
ME = "/api/admin/auth/me"
FARMS = "/api/admin/masterdata/farms"
PLOTS = "/api/admin/masterdata/plots"
EMPLOYEES = "/api/admin/masterdata/employees"
PLANS = "/api/admin/production/plans"
TASKS = "/api/admin/production/tasks"
RECORDS = "/api/admin/production/work-records"
SCOUTING = "/api/admin/production/scouting-records"

START = "2026-03-01T00:00:00+08:00"
END = "2026-06-01T00:00:00+08:00"
PLANNED = "2026-03-10T08:00:00+08:00"


@dataclass
class ScopeEnv:
    """预置两个果园的完整数据：A=家人账号归属，B=越权探测目标。"""

    farm_a: str
    farm_b: str
    plot_a: str
    plot_b: str
    task_a: str
    task_b: str
    record_a: str
    record_b: str
    employee_active: str
    employee_inactive: str
    admin: dict[str, str]
    family: dict[str, str]


def _body(resp: httpx.Response) -> dict:
    return resp.json()


async def _create_task(
    client: httpx.AsyncClient, headers: dict[str, str], plot_id: str, title: str
) -> str:
    resp = await client.post(
        TASKS,
        json={
            "plot_id": plot_id,
            "type": "prune",
            "title": title,
            "planned_at": PLANNED,
        },
        headers=headers,
    )
    assert _body(resp)["success"] is True, resp.text
    return _body(resp)["data"]["id"]


async def _create_record(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    plot_id: str,
    operator_id: str | None = None,
) -> str:
    payload: dict = {
        "plot_id": plot_id,
        "kind": "pesticide",
        "material_name": "石硫合剂",
        "quantity": "1.500",
        "unit": "L",
        "operated_at": PLANNED,
    }
    if operator_id is not None:
        payload["operator_employee_id"] = operator_id
    resp = await client.post(RECORDS, json=payload, headers=headers)
    assert _body(resp)["success"] is True, resp.text
    return _body(resp)["data"]["id"]


@pytest_asyncio.fixture
async def scope_env(
    client: httpx.AsyncClient, session_factory: async_sessionmaker[AsyncSession]
) -> ScopeEnv:
    resp = await client.post(
        LOGIN, json={"username": "admin", "password": TEST_PASSWORD}
    )
    admin = {"Authorization": f"Bearer {_body(resp)['data']['access_token']}"}

    # 两个果园 + 各一块地
    farm_a = _body(
        await client.post(FARMS, json={"name": "自家果园"}, headers=admin)
    )["data"]["id"]
    farm_b = _body(
        await client.post(FARMS, json={"name": "邻家果园"}, headers=admin)
    )["data"]["id"]
    plot_a = _body(
        
            await client.post(
                PLOTS, json={"farm_id": farm_a, "name": "A一号地"}, headers=admin
            )
        
    )["data"]["id"]
    plot_b = _body(
        
            await client.post(
                PLOTS, json={"farm_id": farm_b, "name": "B一号地"}, headers=admin
            )
        
    )["data"]["id"]

    # 家人名单：一在职一停用
    employee_active = _body(
        await client.post(EMPLOYEES, json={"name": "阿芳"}, headers=admin)
    )["data"]["id"]
    employee_inactive = _body(
        await client.post(EMPLOYEES, json={"name": "老张"}, headers=admin)
    )["data"]["id"]
    resp = await client.put(
        f"{EMPLOYEES}/{employee_inactive}", json={"status": "inactive"}, headers=admin
    )
    assert _body(resp)["success"] is True, resp.text

    # 预置两侧任务/记录，用于可见性与越权断言
    task_a = await _create_task(client, admin, plot_a, "疏花A")
    task_b = await _create_task(client, admin, plot_b, "疏花B")
    record_a = await _create_record(client, admin, plot_a)
    record_b = await _create_record(client, admin, plot_b)

    # 共机家人账号：绑 farm A + 在职家人员工，权限等同 farm_manager
    async with session_factory() as session:
        role = Role(
            code="family_test",
            name="家人",
            permissions=[
                MASTERDATA_READ,
                MASTERDATA_WRITE,
                PRODUCTION_READ,
                PRODUCTION_WRITE,
            ],
            is_builtin=False,
        )
        session.add(role)
        await session.flush()
        session.add(
            SysUser(
                username="family_test",
                password_hash=hash_password(TEST_PASSWORD),
                name="家人",
                employee_id=employee_active,
                farm_id=farm_a,
                role_id=role.id,
            )
        )
        await session.commit()

    resp = await client.post(
        LOGIN, json={"username": "family_test", "password": TEST_PASSWORD}
    )
    family = {"Authorization": f"Bearer {_body(resp)['data']['access_token']}"}

    return ScopeEnv(
        farm_a=farm_a,
        farm_b=farm_b,
        plot_a=plot_a,
        plot_b=plot_b,
        task_a=task_a,
        task_b=task_b,
        record_a=record_a,
        record_b=record_b,
        employee_active=employee_active,
        employee_inactive=employee_inactive,
        admin=admin,
        family=family,
    )


async def test_login_and_me_carry_farm(
    client: httpx.AsyncClient, scope_env: ScopeEnv
) -> None:
    """验收 §1 前置：登录响应、JWT 载荷、/me 均携带果园归属与员工关联。"""
    resp = await client.post(
        LOGIN, json={"username": "family_test", "password": TEST_PASSWORD}
    )
    data = _body(resp)["data"]
    assert data["user"]["farm_id"] == scope_env.farm_a
    assert data["user"]["employee_id"] == scope_env.employee_active
    payload = pyjwt.decode(
        data["access_token"], settings.jwt_secret, algorithms=[settings.jwt_algorithm]
    )
    assert payload["farm_id"] == scope_env.farm_a

    me = _body(await client.get(ME, headers=scope_env.family))["data"]
    assert me["farm_id"] == scope_env.farm_a
    assert me["employee_id"] == scope_env.employee_active


async def test_family_sees_own_farm_only(
    client: httpx.AsyncClient, scope_env: ScopeEnv
) -> None:
    """验收 §1：家人可见性 = 本果园全量，他 farm 数据不可见。"""
    farm_ids = [
        f["id"]
        for f in _body(await client.get(FARMS, headers=scope_env.family))["data"]["list"]
    ]
    assert farm_ids == [scope_env.farm_a]

    plot_ids = [
        p["id"]
        for p in _body(await client.get(PLOTS, headers=scope_env.family))["data"]["list"]
    ]
    assert plot_ids == [scope_env.plot_a]

    # 查询参数不可放宽：显式传他 farm_id 仍只回本果园（H5-0 强制点）
    resp = await client.get(
        PLOTS, params={"farm_id": scope_env.farm_b}, headers=scope_env.family
    )
    plot_ids = [p["id"] for p in _body(resp)["data"]["list"]]
    assert plot_ids == [scope_env.plot_a]

    task_ids = [
        t["id"]
        for t in _body(await client.get(TASKS, headers=scope_env.family))["data"]["list"]
    ]
    assert task_ids == [scope_env.task_a]

    record_ids = [
        r["id"]
        for r in _body(await client.get(RECORDS, headers=scope_env.family))["data"]["list"]
    ]
    assert record_ids == [scope_env.record_a]


async def test_family_cross_farm_forbidden(
    client: httpx.AsyncClient, scope_env: ScopeEnv
) -> None:
    """验收 §2：对他 farm 资源详情/更新/删除/引用创建统一 1106。"""
    # 详情
    for url in (
        f"{TASKS}/{scope_env.task_b}",
        f"{PLOTS}/{scope_env.plot_b}",
        f"{FARMS}/{scope_env.farm_b}",
        f"{RECORDS}/{scope_env.record_b}",
    ):
        resp = await client.get(url, headers=scope_env.family)
        assert _body(resp)["code"] == SCOPE_NOT_FOUND, f"{url}: {_body(resp)}"

    # 更新 / 删除
    resp = await client.put(
        f"{TASKS}/{scope_env.task_b}", json={"status": "done"}, headers=scope_env.family
    )
    assert _body(resp)["code"] == SCOPE_NOT_FOUND
    resp = await client.delete(f"{TASKS}/{scope_env.task_b}", headers=scope_env.family)
    assert _body(resp)["code"] == SCOPE_NOT_FOUND

    # 借他 farm 地块创建资源（目标资源归属校验）
    resp = await client.post(
        TASKS,
        json={"plot_id": scope_env.plot_b, "type": "prune", "title": "越权", "planned_at": PLANNED},
        headers=scope_env.family,
    )
    assert _body(resp)["code"] == SCOPE_NOT_FOUND
    resp = await client.post(
        PLOTS,
        json={"farm_id": scope_env.farm_b, "name": "越权地"},
        headers=scope_env.family,
    )
    assert _body(resp)["code"] == SCOPE_NOT_FOUND


async def test_family_writes_own_farm(
    client: httpx.AsyncClient, scope_env: ScopeEnv
) -> None:
    """验收 §1/§3：本果园全链路可写，操作人合法值落库一致。"""
    task_id = await _create_task(client, scope_env.family, scope_env.plot_a, "家人建的任务")
    resp = await client.put(
        f"{TASKS}/{task_id}", json={"status": "done"}, headers=scope_env.family
    )
    assert _body(resp)["data"]["status"] == "done"

    record_id = await _create_record(
        client, scope_env.family, scope_env.plot_a, scope_env.employee_active
    )
    detail = _body(await client.get(f"{RECORDS}/{record_id}", headers=scope_env.family))[
        "data"
    ]
    assert detail["operator_employee_id"] == scope_env.employee_active


async def test_operator_roster_validation(
    client: httpx.AsyncClient, scope_env: ScopeEnv
) -> None:
    """验收 §3：操作人不在本果园名单（不存在/停用）→ 拒绝。"""
    resp = await client.post(
        RECORDS,
        json={
            "plot_id": scope_env.plot_a,
            "kind": "pesticide",
            "material_name": "石硫合剂",
            "quantity": "1.500",
            "unit": "L",
            "operator_employee_id": "nonexistent-id",
            "operated_at": PLANNED,
        },
        headers=scope_env.family,
    )
    assert _body(resp)["code"] == PROD_REF_NOT_FOUND

    resp = await client.post(
        RECORDS,
        json={
            "plot_id": scope_env.plot_a,
            "kind": "fertilizer",
            "material_name": "有机肥",
            "quantity": "20.000",
            "unit": "kg",
            "operator_employee_id": scope_env.employee_inactive,
            "operated_at": PLANNED,
        },
        headers=scope_env.family,
    )
    assert _body(resp)["code"] == PROD_REF_NOT_FOUND


async def test_family_cannot_create_farm(
    client: httpx.AsyncClient, scope_env: ScopeEnv
) -> None:
    """果园是范围本身：范围账号不可新建果园（防绕过范围注入）。"""
    resp = await client.post(
        FARMS, json={"name": "家人私建果园"}, headers=scope_env.family
    )
    assert _body(resp)["code"] == AUTH_FORBIDDEN


async def test_family_missing_resource_is_1106(
    client: httpx.AsyncClient, scope_env: ScopeEnv
) -> None:
    """范围账号视角下"不存在"与"不属于"不可区分（不泄露存在性）。"""
    resp = await client.get(f"{TASKS}/nonexistent-task", headers=scope_env.family)
    assert _body(resp)["code"] == SCOPE_NOT_FOUND


async def test_global_admin_unaffected(
    client: httpx.AsyncClient, scope_env: ScopeEnv
) -> None:
    """全局账号（farm_id 空）行为不变：两园全量可见、缺失仍 1302、可建园。"""
    data = _body(await client.get(TASKS, headers=scope_env.admin))["data"]
    assert data["total"] == 2

    resp = await client.get(f"{TASKS}/nonexistent-task", headers=scope_env.admin)
    assert _body(resp)["code"] == PROD_TASK_NOT_FOUND

    resp = await client.post(FARMS, json={"name": "全局新建果园"}, headers=scope_env.admin)
    assert _body(resp)["success"] is True


async def test_seed_family_account() -> None:
    """seed 家人账号：无果园跳过；有果园幂等创建并双向关联。"""
    security._hasher = PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1)
    engine = create_async_engine("sqlite+aiosqlite://")
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)

        async with factory() as session:
            await seed_roles(session)
            await session.commit()
            await seed_family_account(session)
            await session.commit()
        async with factory() as session:
            user = (
                await session.scalars(
                    select(SysUser).where(SysUser.username == FAMILY_USERNAME)
                )
            ).first()
        assert user is None  # 无果园时跳过

        async with factory() as session:
            session.add(Farm(name="自家果园"))
            await session.commit()
        for _ in range(2):  # 重复执行，模拟重复部署
            async with factory() as session:
                await seed_family_account(session)
                await session.commit()

        async with factory() as session:
            users = (
                await session.scalars(
                    select(SysUser).where(SysUser.username == FAMILY_USERNAME)
                )
            ).all()
        assert len(users) == 1
        assert users[0].farm_id is not None
        assert users[0].employee_id is not None
    finally:
        await engine.dispose()
