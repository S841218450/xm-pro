"""采集器能力下发：前端据此渲染表单（静态枚举，非业务分页）。"""

from fastapi import APIRouter

from app.core.http.response import Envelope, ok

from .. import service
from ..schemas import CollectorOut
from ._deps import CanRead

router = APIRouter()


@router.get("/collectors", response_model=Envelope[list[CollectorOut]], summary="采集器能力清单")
async def collectors_catalog(_user: CanRead) -> Envelope[list[CollectorOut]]:
    """返回已启用的采集器：参数 schema、可采字段、风险档与礼貌参数。"""
    return ok(service.list_collectors_out())
