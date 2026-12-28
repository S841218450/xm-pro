"""过滤规则路由：CRUD、停用、试匹配（写操作需 decision:write）。"""

from typing import Annotated

from fastapi import Depends

from app.core.http.pagination import PageData, page_data
from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router

from .. import service
from ..schemas import (
    FilterRuleIn,
    FilterRuleOut,
    FilterRuleQuery,
    FilterRuleUpdate,
    RuleTestIn,
    RuleTestOut,
)
from ._deps import CanRead, CanWrite, SessionDep

router = make_router()


@router.get("/rules", response_model=Envelope[PageData[FilterRuleOut]], summary="过滤规则列表")
async def list_rules(
    q: Annotated[FilterRuleQuery, Depends()], session: SessionDep, _user: CanRead
) -> Envelope[PageData[FilterRuleOut]]:
    items, total = await service.list_rules(session, q)
    return ok(page_data(items, total, q))


@router.post("/rules", response_model=Envelope[FilterRuleOut], summary="新建过滤规则")
async def create_rule(
    payload: FilterRuleIn, session: SessionDep, _user: CanWrite
) -> Envelope[FilterRuleOut]:
    return ok(await service.create_rule(session, payload), msg="已创建")


@router.put("/rules/{rule_id}", response_model=Envelope[FilterRuleOut], summary="更新过滤规则")
async def update_rule(
    rule_id: str, payload: FilterRuleUpdate, session: SessionDep, _user: CanWrite
) -> Envelope[FilterRuleOut]:
    """修改即升版本（version + 1），跑批按当时版本落 filtered_by 标签。"""
    return ok(await service.update_rule(session, rule_id, payload), msg="已更新")


@router.delete("/rules/{rule_id}", response_model=Envelope[None], summary="停用过滤规则")
async def disable_rule(rule_id: str, session: SessionDep, _user: CanWrite) -> Envelope[None]:
    await service.disable_rule(session, rule_id)
    return ok(None, msg="已停用")


@router.post("/rules/test-match", response_model=Envelope[RuleTestOut], summary="规则试匹配")
async def test_rules(
    payload: RuleTestIn, session: SessionDep, _user: CanRead
) -> Envelope[RuleTestOut]:
    """粘贴标题/摘要即时判定（内置规则 + 启用中的用户规则），不落库、不回源。"""
    return ok(await service.test_rules(session, payload))
