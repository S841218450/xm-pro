"""政策/资讯路由：列表、详情、已读标记（只读为主）。"""

from typing import Annotated

from fastapi import Depends

from app.core.http.pagination import PageData, page_data
from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router

from .. import service
from ..schemas import InfoIn, InfoOut, InfoQuery, InfoTranscribeIn, SubmitReceiptOut
from ._deps import CanRead, CanWrite, SessionDep

router = make_router()


@router.get("/infos", response_model=Envelope[PageData[InfoOut]], summary="政策/资讯列表")
async def list_infos(
    q: Annotated[InfoQuery, Depends()], session: SessionDep, _user: CanRead
) -> Envelope[PageData[InfoOut]]:
    items, total = await service.list_infos(session, q)
    return ok(page_data(items, total, q))


@router.get("/infos/{info_id}", response_model=Envelope[InfoOut], summary="政策/资讯详情")
async def get_info(info_id: str, session: SessionDep, _user: CanRead) -> Envelope[InfoOut]:
    return ok(await service.get_info(session, info_id))


@router.post("/infos/{info_id}/read", response_model=Envelope[InfoOut], summary="标记已读/未读")
async def set_read(
    info_id: str, session: SessionDep, _user: CanWrite, read: bool = True
) -> Envelope[InfoOut]:
    return ok(await service.set_read(session, info_id, read), msg="已更新")


@router.post("/infos", response_model=Envelope[InfoOut], summary="人工录入政策/资讯")
async def create_info(
    payload: InfoIn, session: SessionDep, _user: CanWrite
) -> Envelope[InfoOut]:
    """采集关闭时手工录一条政策/资讯（按链接或标题+日期指纹去重，不存原文）。"""
    return ok(await service.create_info(session, payload), msg="已录入")


@router.post(
    "/infos/{info_id}/transcribe",
    response_model=Envelope[SubmitReceiptOut],
    summary="手动提交视频转写",
)
async def transcribe_info(
    info_id: str,
    payload: InfoTranscribeIn,
    session: SessionDep,
    _user: CanWrite,
) -> Envelope[SubmitReceiptOut]:
    """管理入口：对一条基底资讯手动提交转写（平台未给时按 source_url 识别）。"""
    return ok(await service.transcribe_info(session, info_id, payload), msg="已提交")
