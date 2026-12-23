"""mobile home 今日页聚合测试：四块摘要、数据范围、口径断言。

验收（V1 §7）：一次请求返回任务/进度/预警/价格四块摘要，不内嵌明细；
范围账号只见本果园（越权不可见，非 1106——聚合直接过滤）；全局账号
回全量。时间口径：东八区「今日」，测试用 today_bounds 构造时间无关的
任务时间戳（任意时刻运行断言一致）。
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.auth.models import Role, SysUser
from app.modules.auth.security import hash_password
from app.modules.decision.models import PRICE_CATEGORY_PRODUCE, GoodsPriceSnapshot
from app.modules.mobile.service import now_local, today_bounds
from tests.conftest import TEST_PASSWORD

pytestmark = pytest.mark.asyncio

LOGIN = "/api/admin/auth/login"
FARMS = "/api/admin/masterdata/farms"
PLOTS = "/api/admin/masterdata/plots"
EMPLOYEES = "/api/admin/masterdata/employees"
TASKS = "/api/admin/production/tasks"
SCOUTING = "/api/admin/production/scouting-records"
HOME = "/api/mobile/home"

HOME_TZINFO = ZoneInfo("Asia/Shanghai")


@dataclass
class MobileEnv:
    farm_a: str
    employee_mine: str
    task_overdue_mine: str
    task_overdue_old: str
    task_today_open2: str
    task_today_open: str
    task_farm_b: str
    admin: dict[str, str]
    family: dict[str, str]


def _body(resp: httpx.Response) -> dict:
    return resp.json()


@pytest_asyncio.fixture
async def mobile_env(
    client: httpx.AsyncClient, session_factory: async_sessionmaker[AsyncSession]
) -> MobileEnv:
    resp = await client.post(LOGIN, json={"username": "admin", "password": TEST_PASSWORD})
    admin = {"Authorization": f"Bearer {_body(resp)['data']['access_token']}"}

    farm_a = _body(await client.post(FARMS, json={"name": "自家果园"}, headers=admin))["data"]["id"]
    farm_b = _body(await client.post(FARMS, json={"name": "邻家果园"}, headers=admin))["data"]["id"]
    plot_a = _body(
        await client.post(PLOTS, json={"farm_id": farm_a, "name": "A一号地"}, headers=admin)
    )["data"]["id"]
    plot_b = _body(
        await client.post(PLOTS, json={"farm_id": farm_b, "name": "B一号地"}, headers=admin)
    )["data"]["id"]
    employee_mine = _body(
        await client.post(EMPLOYEES, json={"name": "阿芳"}, headers=admin)
    )["data"]["id"]

    # 时间无关构造：now/today 边界统一东八区
    now = datetime.now(HOME_TZINFO)
    start, end = today_bounds(now)

    async def _create_task(
        plot_id: str, title: str, planned_at: str, assignee_id: str | None = None
    ) -> str:
        payload: dict = {
            "plot_id": plot_id,
            "type": "prune",
            "title": title,
            "planned_at": planned_at,
        }
        if assignee_id:
            payload["assignee_id"] = assignee_id
        data = _body(await client.post(TASKS, json=payload, headers=admin))["data"]
        return data["id"]

    def _iso(value: datetime) -> str:
        return value.isoformat()

    task_overdue_mine = await _create_task(
        plot_a, "疏果（顺延）", _iso(start - timedelta(hours=2)), employee_mine
    )
    task_overdue_old = await _create_task(plot_a, "涂白（顺延）", _iso(start - timedelta(days=2)))
    task_today_open = await _create_task(plot_a, "套袋", _iso(end - timedelta(minutes=60)))
    task_today_open2 = await _create_task(plot_a, "早班巡园", _iso(start + timedelta(minutes=60)))
    done_today = await _create_task(plot_a, "已完成任务", _iso(start + timedelta(minutes=30)))
    resp = await client.put(f"{TASKS}/{done_today}", json={"status": "done"}, headers=admin)
    assert _body(resp)["success"] is True, resp.text
    await _create_task(plot_a, "三天后", _iso(now + timedelta(days=3)))
    task_farm_b = await _create_task(plot_b, "邻家任务", _iso(end - timedelta(minutes=60)))

    # 巡园关注：A 中度计入、A 轻微不计、B 严重不计（家人视角）
    for plot_id, severity in ((plot_a, "medium"), (plot_a, "low"), (plot_b, "high")):
        resp = await client.post(
            SCOUTING,
            json={
                "plot_id": plot_id,
                "found_at": _iso(now - timedelta(hours=1)),
                "issue_type": "斑点",
                "severity": severity,
            },
            headers=admin,
        )
        assert _body(resp)["success"] is True, resp.text

    # 价格卡：产地价两条品种 + 一条化肥（排除）；同品种留旧样本验证取最新
    now_utc = datetime.now(UTC)

    def _price(variety: str, category: str, price: str, at: datetime) -> GoodsPriceSnapshot:
        return GoodsPriceSnapshot(
            source="smoke",
            category=category,
            region="南宁",
            variety=variety,
            price=Decimal(price),
            unit="元/斤",
            sample_at=at,
            source_url=f"https://example.test/{variety}",
        )

    async with session_factory() as session:
        session.add_all(
            [
                _price("红富士", PRICE_CATEGORY_PRODUCE, "3.50", now_utc - timedelta(days=2)),
                _price("红富士", PRICE_CATEGORY_PRODUCE, "3.80", now_utc - timedelta(hours=1)),
                _price("嘎啦", PRICE_CATEGORY_PRODUCE, "4.20", now_utc - timedelta(hours=2)),
                _price("尿素", "fertilizer", "1.00", now_utc - timedelta(minutes=30)),
            ]
        )
        await session.commit()

    # 共机家人账号：绑 farm A + 员工档案；/mobile/* 仅要求登录，权限空即可
    async with session_factory() as session:
        role = Role(
            code="family_home_test", name="家人", permissions=[], is_builtin=False
        )
        session.add(role)
        await session.flush()
        session.add(
            SysUser(
                username="family_home_test",
                password_hash=hash_password(TEST_PASSWORD),
                name="家人",
                employee_id=employee_mine,
                farm_id=farm_a,
                role_id=role.id,
            )
        )
        await session.commit()

    resp = await client.post(
        LOGIN, json={"username": "family_home_test", "password": TEST_PASSWORD}
    )
    family = {"Authorization": f"Bearer {_body(resp)['data']['access_token']}"}

    return MobileEnv(
        farm_a=farm_a,
        employee_mine=employee_mine,
        task_overdue_mine=task_overdue_mine,
        task_overdue_old=task_overdue_old,
        task_today_open2=task_today_open2,
        task_today_open=task_today_open,
        task_farm_b=task_farm_b,
        admin=admin,
        family=family,
    )


async def test_home_requires_login(client: httpx.AsyncClient) -> None:
    """/mobile/* 只要求登录：无令牌 401（1102），不泄业务数据。"""
    resp = await client.get(HOME)
    assert resp.status_code == 401
    assert _body(resp)["code"] == 1102


async def test_family_home_blocks(
    client: httpx.AsyncClient, mobile_env: MobileEnv
) -> None:
    """家人视角：四块摘要齐、范围只含本果园、本人任务在前。"""
    data = _body(await client.get(HOME, headers=mobile_env.family))["data"]

    # date = 东八区今日
    assert data["date"] == datetime.now(HOME_TZINFO).date().isoformat()

    # 进度：今日计划任务 total=3（早班巡园+套袋+已完成），done=1
    assert data["tasks"]["total"] == 3
    assert data["tasks"]["done"] == 1

    # 逾期与列表自洽（时间无关）：列表含全部 open（planned_at ≤ 今日末），
    # 其中计划时间已过当前时刻的即为逾期——今日内待做任务是否已过点
    # 取决于运行时刻，不硬编码条数。测试库 SQLite 落库截断时区，出参是无偏移
    # 的东八区墙上时间，比较基准必须同口径（用 UTC now 会漏算晚于 UTC 时刻的任务）
    now2 = now_local().replace(tzinfo=None)
    planned = [datetime.fromisoformat(item["planned_at"]) for item in data["tasks"]["items"]]
    assert data["tasks"]["overdue"] == sum(1 for t in planned if t < now2)

    # items：open 且不晚于今日末 → 两条顺延 + 今日两条待做；本人在前；
    # 明细字段不内嵌（卡片列之外无 remark/farm_id）
    ids = [item["id"] for item in data["tasks"]["items"]]
    assert ids == [
        mobile_env.task_overdue_mine,
        mobile_env.task_overdue_old,
        mobile_env.task_today_open2,
        mobile_env.task_today_open,
    ]
    first = data["tasks"]["items"][0]
    assert first["is_mine"] is True
    assert first["assignee_name"] == "阿芳"
    assert first["plot_name"] == "A一号地"
    assert set(first) == {
        "id",
        "type",
        "title",
        "plot_name",
        "assignee_name",
        "status",
        "planned_at",
        "is_mine",
    }

    # 预警：只算本果园近 7 日非 low
    assert data["alerts"]["scouting_attention"] == 1
    assert data["alerts"]["weather"] is None

    # 价格卡：产地价按最新采样倒序，化肥排除；最新价与样本数正确
    prices = data["prices"]["items"]
    assert [item["variety"] for item in prices] == ["红富士", "嘎啦"]
    assert prices[0]["latest_price"] == "3.80"
    assert prices[0]["samples"] == 2
    assert prices[0]["regions"] == ["南宁"]


async def test_admin_home_sees_all_farms(
    client: httpx.AsyncClient, mobile_env: MobileEnv
) -> None:
    """全局账号：回全量（邻家任务进聚合）。"""
    data = _body(await client.get(HOME, headers=mobile_env.admin))["data"]
    assert data["tasks"]["total"] == 4  # A 今日三条 + B 一条
    assert data["tasks"]["done"] == 1
    assert all(item["is_mine"] is False for item in data["tasks"]["items"])  # 无员工档案
    # B 任务计划时间与 A 套袋相同，创建更晚（雪花 id 有序）排最后
    assert data["tasks"]["items"][-1]["id"] == mobile_env.task_farm_b
