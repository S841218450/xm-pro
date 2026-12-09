"""FastAPI 应用入口。

中间件顺序：异常处理（B0 骨架先注册 BizError/兜底 handler）→ request_id（B1 补）。
路由挂载：health 现有；业务模块（modules/）按批次加入。
"""

from fastapi import FastAPI, Request

from app.core.exceptions import BizError, envelope_error
from app.core.logging import setup_logging
from app.routers.health import router as health_router


def create_app() -> FastAPI:
    setup_logging()
    app = FastAPI(title="xm-pro", docs_url=None, redoc_url=None, openapi_url=None)

    @app.exception_handler(BizError)
    async def biz_error_handler(_: Request, exc: BizError) -> object:
        return envelope_error(exc.code, exc.msg)

    @app.exception_handler(Exception)
    async def unhandled_handler(_: Request, exc: Exception) -> object:
        # 兜底：不让异常裸奔；详细栈走日志，不回给客户端
        from loguru import logger

        logger.exception(exc)
        return envelope_error(1000, "服务内部错误")

    app.include_router(health_router)
    return app


app = create_app()
