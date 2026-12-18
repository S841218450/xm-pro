#!/usr/bin/env python3
"""采集链路端到端验收脚本（方案级，非 pytest 回归）。

链路：HTTP 接口建计划 → 手动触发 → worker 领取 → pipeline → Node 解析 →
      指纹去重/过滤 → 基底落库 → 执行详情与事件时间线。

用法：
    uv run python scripts/verify_collect_e2e.py            # 真连政务站（需外网）
    uv run python scripts/verify_collect_e2e.py --fixture   # 强制用固定样本

退出码：0 通过 / 1 断言失败 / 2 前置缺失（如 Node 不可用）。
数据库：默认临时 SQLite（不碰配置里的真实库）；
       传 `--database-url` 可打真实库（需先 `alembic upgrade head`），数据保留供页面查看。
"""

from __future__ import annotations

import argparse
import asyncio
import shutil
import sys
import tempfile
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = API_ROOT.parents[2]
sys.path.insert(0, str(API_ROOT))

import httpx  # noqa: E402
from sqlalchemy import func, select  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402

import app.db.models  # noqa: F401,E402
from app.core.http.idempotency import InMemoryIdempotencyStore  # noqa: E402
from app.core.session_store import InMemorySessionStore, get_session_store  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_session  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.auth.models import Role, SysUser  # noqa: E402
from app.modules.auth.security import hash_password  # noqa: E402
from app.modules.decision.cooldown import InMemoryCooldownStore, get_cooldown_store  # noqa: E402
from app.modules.decision.execution.http_fetcher import FetchError, HttpxFetcher  # noqa: E402
from app.modules.decision.execution.js_parser import NodeParser  # noqa: E402
from app.modules.decision.jobs import CollectDeps, make_collect_handler  # noqa: E402
from app.modules.decision.models import CollectBaseItem, CollectRawItem  # noqa: E402
from app.worker.consumer import ConsumerConfig, JobConsumer  # noqa: E402

BASE = "/api/admin/decision"
args_database_url: str | None = None
PASSWORD = "Passw0rd!2026"
COLUMN_URL = "http://nynct.gxzf.gov.cn/xxgk/jcxxgk/tzgg/"
FIXTURE = REPO_ROOT / "packages" / "extractor" / "fixtures" / "gov_list.shtml"


class Fetcher:
    """默认真连；--fixture 或连接失败时回退固定样本，并记录实际来源。"""

    def __init__(self, force_fixture: bool) -> None:
        self.force_fixture = force_fixture
        self.real = HttpxFetcher(timeout_seconds=8.0)
        self.used_fixture = force_fixture

    async def fetch(self, target) -> str:
        if not self.force_fixture:
            try:
                html = await self.real.fetch(target)
                print(f"  [fetch] 真实抓取 {target.url}（{len(html)} 字节）")
                return html
            except FetchError as exc:
                print(f"  [fetch] 真实抓取失败（{exc}），回退固定样本")
        self.used_fixture = True
        return FIXTURE.read_text(encoding="utf-8")


async def run(force_fixture: bool) -> int:
    if args_database_url:
        workdir = None
        engine = create_async_engine(args_database_url)
        print(f"目标库：{args_database_url.split('@')[-1]}")
    else:
        workdir = Path(tempfile.mkdtemp(prefix="orchard-e2e-"))
        engine = create_async_engine(f"sqlite+aiosqlite:///{workdir / 'e2e.db'}")
        print("目标库：临时 SQLite")
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with factory() as session:
        role = await session.scalar(select(Role).where(Role.code == "super_admin"))
        if role is None:
            role = Role(code="super_admin", name="超管", permissions=["*"], is_builtin=True)
            session.add(role)
            await session.flush()
        user = await session.scalar(select(SysUser).where(SysUser.username == "admin"))
        if user is None:
            session.add(
                SysUser(
                    username="admin",
                    password_hash=hash_password(PASSWORD),
                    name="管理员",
                    role_id=role.id,
                )
            )
        await session.commit()

    async def override_session():
        async with factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_session_store] = lambda: InMemorySessionStore()
    app.dependency_overrides[get_cooldown_store] = lambda: InMemoryCooldownStore()
    app.state.idempotency_store = InMemoryIdempotencyStore()

    failures: list[str] = []
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://e2e") as client:
            login = await client.post(
                "/api/admin/auth/login", json={"username": "admin", "password": PASSWORD}
            )
            if login.status_code == 200 and login.json().get("success"):
                token = login.json()["data"]["access_token"]
                print("登录：接口登录成功")
            else:
                # 真实库里可能已有同名账号且密码不同：直接签发 token，不修改用户数据
                async with factory() as session:
                    existing = await session.scalar(
                        select(SysUser).where(SysUser.username == "admin")
                    )
                if existing is None:
                    print("登录失败：无可用账号")
                    return 1
                from app.modules.auth.security import create_access_token

                token, _ = create_access_token(existing.id, existing.username)
                print("登录：账号已存在（密码未知），改为直接签发 token")
            headers = {"Authorization": f"Bearer {token}"}

            catalog = (await client.get(f"{BASE}/collectors", headers=headers)).json()["data"]
            print("采集器：", [item["code"] for item in catalog])
            if "gx_gov" not in [item["code"] for item in catalog]:
                failures.append("采集器清单缺少 gx_gov")

            payload = {
                "name": "E2E 政务政策采集",
                "mode": "backfill",
                "subtasks": [
                    {
                        "collector_code": "gx_gov",
                        "keywords": ["公示", "通知"],
                        "params": {"sites": [COLUMN_URL]},
                        "fields": ["title", "source_url", "publish_time"],
                        "max_pages_per_keyword": 2,
                    }
                ],
            }
            created = await client.post(f"{BASE}/plans", json=payload, headers=headers)
            plan = created.json()["data"]
            if created.json()["code"] != 0:
                failures.append(f"建计划失败：{created.json()['msg']}")
                return 1

            triggered = await client.post(f"{BASE}/plans/{plan['id']}/trigger", headers=headers)
            run_ids = triggered.json()["data"]["run_ids"]
            if len(run_ids) != 1:
                failures.append("触发未产生 1 条 run")

            fetcher = Fetcher(force_fixture)
            deps = CollectDeps(
                fetcher=fetcher,
                parser=NodeParser(),
                sleep=asyncio.sleep,
                cooldown=InMemoryCooldownStore(),
            )
            consumer = JobConsumer(
                session_factory=factory,
                config=ConsumerConfig(
                    worker_id="e2e-worker", max_concurrent=1, poll_interval_seconds=0.01
                ),
                handlers={"collect": make_collect_handler(factory, deps)},
            )
            await consumer.run_once()

            detail = (await client.get(f"{BASE}/runs/{run_ids[0]}", headers=headers)).json()["data"]
            stats = detail["stats"] or {}
            print("状态：", detail["status"], "统计：", stats)
            print("事件：", [event["stage"] for event in detail["events"]])
            if detail["status"] != "succeeded":
                failures.append(f"run 未成功：{detail['error']}")
            if stats.get("fetched", 0) <= 0:
                failures.append("未抓到任何条目")
            if stats.get("persisted", 0) <= 0:
                failures.append("没有条目入基底")
            if not detail["events"]:
                failures.append("没有事件时间线")

        async with factory() as session:
            raw = await session.scalar(select(func.count(CollectRawItem.id))) or 0
            base = await session.scalar(select(func.count(CollectBaseItem.id))) or 0
        source = "固定样本" if fetcher.used_fixture else "真实站点"
        print(f"落库：raw={raw} base={base} 抓取来源={source}")
        if base <= 0:
            failures.append("基底为空")
    finally:
        await engine.dispose()
        if workdir is not None:
            shutil.rmtree(workdir, ignore_errors=True)

    if failures:
        print("验收失败：")
        for item in failures:
            print("  -", item)
        return 1
    print("验收通过")
    return 0


def main() -> int:
    if shutil.which("node") is None:
        print("前置缺失：未安装 node（解析器依赖 Node 桥）", file=sys.stderr)
        return 2
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", action="store_true", help="强制使用固定样本，不连外网")
    parser.add_argument("--database-url", default=None, help="真实库连接串（默认临时 SQLite）")
    args = parser.parse_args()
    global args_database_url
    args_database_url = args.database_url
    return asyncio.run(run(args.fixture))


if __name__ == "__main__":
    sys.exit(main())
