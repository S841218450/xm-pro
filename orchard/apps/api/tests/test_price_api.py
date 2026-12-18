"""价格时序接口测试：序列聚合、品种排行、筛选与空态。"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401
from app.db.base import Base
from app.main import app
from app.modules.decision import repo
from app.modules.decision.models import GoodsPriceSnapshot
from app.modules.decision.schemas import PriceManualIn, PriceQuery
from app.modules.decision.service import prices as price_service

pytestmark = pytest.mark.asyncio
NOW = datetime(2026, 12, 11, 2, 0, tzinfo=UTC)


@pytest_asyncio.fixture
async def session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as s:
        yield s
    await engine.dispose()


def _row(variety: str, region: str, price: str, days_ago: int) -> GoodsPriceSnapshot:
    return GoodsPriceSnapshot(
        source="hui_nong",
        region=region,
        variety=variety,
        price=Decimal(price),
        unit="元/斤",
        sample_at=NOW - timedelta(days=days_ago),
        source_url=f"http://h/{variety}/{days_ago}",
    )


async def test_series_aggregates_and_change(session: AsyncSession) -> None:
    session.add_all(
        [
            _row("沃柑", "武鸣区", "2.40", 3),
            _row("沃柑", "武鸣区", "2.50", 2),
            _row("沃柑", "武鸣区", "2.60", 1),
        ]
    )
    await session.flush()

    series = await price_service.get_series(session, PriceQuery(variety="沃柑", days=30))

    assert series.variety == "沃柑"
    assert [p.price for p in series.points] == ["2.40", "2.50", "2.60"]
    assert series.summary.count == 3
    assert series.summary.min_price == "2.40"
    assert series.summary.max_price == "2.60"
    assert series.summary.change_pct == pytest.approx(8.33, abs=0.01)


async def test_series_filters_by_region_and_days(session: AsyncSession) -> None:
    session.add_all(
        [
            _row("沃柑", "武鸣区", "2.40", 1),
            _row("沃柑", "荔浦市", "3.10", 1),
            _row("沃柑", "武鸣区", "9.99", 200),  # 超出 90 天窗口
        ]
    )
    await session.flush()

    series = await price_service.get_series(
        session, PriceQuery(variety="沃柑", region="武鸣区", days=90)
    )

    assert [p.price for p in series.points] == ["2.40"]


async def test_series_defaults_to_latest_variety(session: AsyncSession) -> None:
    session.add_all([_row("砂糖橘", "荔浦市", "3.10", 5), _row("鹿茸菇", "望花区", "29.01", 1)])
    await session.flush()

    series = await price_service.get_series(session, PriceQuery(days=30))

    assert series.variety == "鹿茸菇"  # 最新采样时间更近


async def test_same_day_points_are_averaged(session: AsyncSession) -> None:
    """同一品种同一天多产区 → 日均价一个点（否则图上锯齿、涨跌幅被产区排序干扰）。"""
    session.add_all(
        [
            _row("松树菌", "瑞金市", "40.00", 1),
            _row("松树菌", "清苑区", "50.00", 1),
            _row("松树菌", "瑞金市", "60.00", 0),
        ]
    )
    await session.flush()

    series = await price_service.get_series(session, PriceQuery(variety="松树菌", days=30))

    assert len(series.points) == 2
    assert series.points[0].price == "45.00"  # (40+50)/2
    assert series.points[1].price == "60.00"
    assert series.summary.count == 2


async def test_varieties_ranked_by_latest(session: AsyncSession) -> None:
    session.add_all([_row("沃柑", "武鸣区", "2.43", 2), _row("鹿茸菇", "望花区", "29.01", 1)])
    await session.flush()

    rows = await repo.list_price_varieties(session, since=NOW - timedelta(days=30), limit=10)

    assert [row[0] for row in rows] == ["鹿茸菇", "沃柑"]
    assert rows[1][2] == 1  # 样本数
    assert rows[1][3] == "2.43"  # 最新价


async def test_category_separates_fertilizer_and_produce(session: AsyncSession) -> None:
    """同名品种不跨分类合并：产地价「沃柑」与农资「尿素」各自成序列。"""
    session.add_all(
        [
            _row("沃柑", "武鸣区", "2.43", 1),
            GoodsPriceSnapshot(
                source="manual",
                category="fertilizer",
                region="南宁市青秀区长塘镇",
                variety="尿素",
                price=Decimal("110.00"),
                unit="元/袋",
                sample_at=NOW - timedelta(days=1),
                source_url="",
                raw={"manual": True, "spec": "50kg/袋", "store": "长塘镇农资店"},
            ),
        ]
    )
    await session.flush()

    fertilizer = await price_service.get_series(session, PriceQuery(days=30, category="fertilizer"))
    produce = await price_service.get_series(session, PriceQuery(days=30, category="produce"))

    assert fertilizer.variety == "尿素"
    assert fertilizer.points[0].price == "110.00"
    assert produce.variety == "沃柑"


async def test_empty_state_returns_zero_points(session: AsyncSession) -> None:
    series = await price_service.get_series(session, PriceQuery(days=30))

    assert series.summary.count == 0
    assert series.points == []


async def test_http_shape(client: httpx.AsyncClient, admin_headers: dict[str, str]) -> None:
    response = await client.get("/api/admin/decision/prices/series?days=30", headers=admin_headers)

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["points"] == []
    assert body["summary"]["count"] == 0


async def test_http_varieties_shape(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    response = await client.get(
        "/api/admin/decision/prices/varieties?days=30", headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["data"] == []


def test_app_routes_registered() -> None:
    """路由确实挂到应用上（OpenAPI 是最稳的检查点，兼容不同 router 实现）。"""
    paths = set(app.openapi()["paths"])
    assert "/api/admin/decision/prices/series" in paths
    assert "/api/admin/decision/prices/varieties" in paths


async def test_manual_price_keeps_spec_and_store_in_raw(session: AsyncSession) -> None:
    """农资本地零售只能人工录：包装/门店先落 raw，分类落 category（B4）。"""
    payload = PriceManualIn(
        category="fertilizer",
        variety="尿素",
        region="南宁市青秀区长塘镇",
        price=Decimal("110.00"),
        unit="元/袋",
        sample_at=NOW,
        spec="50kg/袋",
        store="长塘镇农资店",
    )

    out = await price_service.create_price(session, payload)

    assert out.category == "fertilizer"
    assert out.price == "110.00"
    row = await repo.get_price_snapshot(
        session,
        source="manual",
        category="fertilizer",
        region=payload.region,
        variety=payload.variety,
        sample_at=NOW,
    )
    assert row is not None
    assert row.raw["spec"] == "50kg/袋"
    assert row.raw["store"] == "长塘镇农资店"


async def test_manual_price_duplicate_rejected_per_category(session: AsyncSession) -> None:
    """同一采样时刻幂等，且分类参与判重：产地价与农资价互不干扰。"""
    base = PriceManualIn(
        category="fertilizer",
        variety="尿素",
        region="南宁市青秀区长塘镇",
        price=Decimal("110.00"),
        sample_at=NOW,
    )
    await price_service.create_price(session, base)

    from app.core.http.error_codes import DECISION_DUPLICATE
    from app.core.http.exceptions import BizError

    with pytest.raises(BizError) as exc:
        await price_service.create_price(session, base)
    assert exc.value.code == DECISION_DUPLICATE

    other_category = base.model_copy(update={"category": "produce"})
    created = await price_service.create_price(session, other_category)
    assert created.category == "produce"
