"""采集监控路由：总览、开关、按采集器手动触发（写操作需 decision:write）。"""


from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router

from .. import service
from ..schemas import CollectSwitchIn, CollectSwitchOut, MonitorOverviewOut, TriggerResultOut
from ._deps import CanRead, CanWrite, CooldownDep, SessionDep

router = make_router()


@router.get(
    "/monitor/overview",
    response_model=Envelope[MonitorOverviewOut],
    summary="采集监控总览",
)
async def monitor_overview(
    session: SessionDep, cooldown: CooldownDep, _user: CanRead
) -> Envelope[MonitorOverviewOut]:
    """今日/近 7 日统计、冷却状态、各采集器最后运行与开关。"""
    return ok(await service.monitor_overview(session, cooldown))


@router.put(
    "/monitor/switches",
    response_model=Envelope[CollectSwitchOut],
    summary="更新采集开关",
)
async def update_switches(
    payload: CollectSwitchIn, session: SessionDep, _user: CanWrite
) -> Envelope[CollectSwitchOut]:
    """总开关 + 采集器级开关；关停后调度不入队、worker 取消排队任务。"""
    return ok(await service.update_switches(session, payload), msg="已保存")


@router.post(
    "/monitor/trigger/{collector_code}",
    response_model=Envelope[TriggerResultOut],
    summary="手动触发采集器",
)
async def trigger_collector(
    collector_code: str,
    session: SessionDep,
    cooldown: CooldownDep,
    _user: CanWrite,
) -> Envelope[TriggerResultOut]:
    """立即入队该采集器一轮（不绕冷却；采集关闭时 2009）。"""
    return ok(
        await service.trigger_collector(session, collector_code, cooldown), msg="已入队"
    )
