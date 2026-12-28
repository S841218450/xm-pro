"""采集工作台路由：清洗漏斗聚合与告警列表。"""

from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router

from .. import service
from ..schemas import FunnelOut, WorkbenchAlertsOut
from ._deps import CanRead, CooldownDep, SessionDep

router = make_router()

FUNNEL_DAYS_MAX = 30


@router.get(
    "/workbench/funnel",
    response_model=Envelope[FunnelOut],
    summary="清洗漏斗（近 N 日聚合）",
)
async def funnel_summary(
    session: SessionDep, _user: CanRead, days: int = 7
) -> Envelope[FunnelOut]:
    """近 N 日全部采集 run 汇总：初始数据 → 过滤去重后 → 最终入库。"""
    return ok(await service.funnel_summary(session, max(1, min(days, FUNNEL_DAYS_MAX))))


@router.get(
    "/workbench/alerts",
    response_model=Envelope[WorkbenchAlertsOut],
    summary="采集告警列表",
)
async def workbench_alerts(
    session: SessionDep, cooldown: CooldownDep, _user: CanRead
) -> Envelope[WorkbenchAlertsOut]:
    """当前冷却 + 近 24h 熔断/空结果/平台被拒事件 + 失败轮次聚合。"""
    return ok(await service.workbench_alerts(session, cooldown))
