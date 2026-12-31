"""采集器能力下发、业务基调、意图换参数草稿、试采。"""


from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router

from .. import service
from ..schemas import (
    CollectorOut,
    LoginHoldReleaseOut,
    ParamDraftIn,
    ParamDraftOut,
    ProbeIn,
    ProbeOut,
    TargetKindOut,
)
from ._deps import CanRead, CanWrite, CooldownDep, SessionDep

router = make_router()


@router.get("/collectors", response_model=Envelope[list[CollectorOut]], summary="采集器能力清单")
async def collectors_catalog(_user: CanRead) -> Envelope[list[CollectorOut]]:
    """返回已启用的采集器：参数 schema、可采字段、风险档与礼貌参数。"""
    return ok(service.list_collectors_out())


@router.get(
    "/collectors/target-kinds",
    response_model=Envelope[list[TargetKindOut]],
    summary="业务基调选项",
)
async def collector_target_kinds(_user: CanRead) -> Envelope[list[TargetKindOut]]:
    """业务基调枚举（产地价格/农资行情/政策公告/前沿资讯/气象预警/农技知识）。"""
    return ok(service.list_target_kinds_out())


@router.post(
    "/collectors/{code}/param-draft",
    response_model=Envelope[ParamDraftOut],
    summary="意图换参数草稿",
)
async def collector_param_draft(
    code: str, payload: ParamDraftIn, _user: CanRead
) -> Envelope[ParamDraftOut]:
    """结构化意图 → 参数草稿 + 建议关键词（不落库；无构建器的采集器只回关键词）。"""
    return ok(service.build_param_draft(code, payload))


@router.post(
    "/collectors/{code}/probe",
    response_model=Envelope[ProbeOut],
    summary="试采一页",
)
async def collector_probe(
    code: str,
    payload: ProbeIn,
    session: SessionDep,
    cooldown: CooldownDep,
    _user: CanWrite,
) -> Envelope[ProbeOut]:
    """单页、限 10 条、不补详情、不落库；总开关/停用/冷却一律不绕行（2001/2007/2009）。"""
    return ok(await service.probe_collector(session, code, payload, cooldown=cooldown))


@router.post(
    "/collectors/{code}/login-hold/release",
    response_model=Envelope[LoginHoldReleaseOut],
    summary="解除登录待处理",
)
async def release_login_hold(
    code: str, session: SessionDep, _user: CanWrite
) -> Envelope[LoginHoldReleaseOut]:
    """人工确认已重新登录后解除 hold；幂等，解除后由调度按常规恢复入队。"""
    return ok(
        await service.release_collector_login_hold(session, code),
        msg="已解除登录待处理",
    )
