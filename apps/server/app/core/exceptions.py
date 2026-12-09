"""统一信封与业务异常。

口径：docs/规范/接口规范.md——业务接口一律 {success, code, data, msg}；
业务错误 HTTP 200 + code 1001+；/api/health 豁免（运维探活直判）。
"""

from typing import Generic, TypeVar

from fastapi.responses import JSONResponse
from pydantic import BaseModel

T = TypeVar("T")


# PEP 695 泛型语法与 pydantic v2 兼容性未定版，维持 TypeVar 写法
class Envelope(BaseModel, Generic[T]):  # noqa: UP046
    success: bool = True
    code: int = 200
    data: T | None = None
    msg: str = "操作成功"


class BizError(Exception):
    """业务错误：HTTP 200 + code 1001+；由全局 handler 转信封。"""

    def __init__(self, code: int, msg: str) -> None:
        super().__init__(msg)
        self.code = code
        self.msg = msg


def envelope_error(code: int, msg: str) -> JSONResponse:
    return JSONResponse(
        status_code=200,
        content=Envelope[None](success=False, code=code, data=None, msg=msg).model_dump(),
    )
