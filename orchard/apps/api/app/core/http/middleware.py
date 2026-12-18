import time

from loguru import logger
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

from app.core.http.context import request_id_var
from app.core.utils import new_request_id


class RequestContextMiddleware(BaseHTTPMiddleware):
    """请求上下文中间件：生成/透传请求 ID，并输出一条访问日志。

    本类只负责写入 request_id_var 与访问日志；其余模块经 core.context 读取。
    """

    def __init__(self, app: ASGIApp, header_name: str = "X-Request-Id") -> None:
        super().__init__(app)
        self.header_name = header_name

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = request.headers.get(self.header_name) or new_request_id()
        token = request_id_var.set(request_id)
        start = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            response.headers[self.header_name] = request_id
            return response
        finally:
            duration_ms = (time.perf_counter() - start) * 1000
            request_id_var.reset(token)
            logger.bind(request_id=request_id).info(
                f"{request.method} {request.url.path} -> {status_code} {duration_ms:.1f}ms"
            )
