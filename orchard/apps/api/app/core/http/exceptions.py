from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from loguru import logger
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.http.context import request_id_var
from app.core.http.error_codes import GENERIC_ERROR, HTTP_ERROR, NOT_FOUND, VALIDATION_ERROR


class BizError(Exception):
    """业务错误：走统一信封返回，HTTP 状态默认 200。"""

    def __init__(self, code: int, msg: str, http_status: int = 200) -> None:
        super().__init__(msg)
        self.code = code
        self.msg = msg
        self.http_status = http_status


def _envelope_response(
    success: bool,
    code: int,
    msg: str,
    data: Any = None,
    status_code: int = 200,
) -> JSONResponse:
    body: dict[str, Any] = {"success": success, "code": code, "data": data, "msg": msg}
    return JSONResponse(status_code=status_code, content=body)


def register_exception_handlers(app: FastAPI) -> None:
    """注册全局异常处理器：所有出口都收敛为统一信封。"""

    @app.exception_handler(BizError)
    async def biz_error_handler(request: Request, exc: BizError) -> JSONResponse:
        return _envelope_response(False, exc.code, exc.msg, status_code=exc.http_status)

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        # HTTP 状态码只表达传输层，业务码必须落在 1xxx 注册表（接口规范 §2）
        code = NOT_FOUND if exc.status_code == 404 else HTTP_ERROR
        return _envelope_response(False, code, str(exc.detail), status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = [
            {
                "loc": list(error.get("loc", [])),
                "msg": error.get("msg"),
                "type": error.get("type"),
            }
            for error in exc.errors()
        ]
        return _envelope_response(False, VALIDATION_ERROR, "参数校验失败", data=errors)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.opt(exception=exc).bind(request_id=request_id_var.get()).error("未处理异常")
        return _envelope_response(False, GENERIC_ERROR, "服务器内部错误", status_code=500)