from collections.abc import AsyncGenerator
from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import ORJSONResponse
from loguru import logger

from app.core.config import settings
from app.core.http.exceptions import register_exception_handlers
from app.core.http.idempotency import IdempotencyMiddleware, get_idempotency_store
from app.core.http.middleware import RequestContextMiddleware
from app.core.http.rate_limit import RateLimitMiddleware, get_rate_limit_store
from app.core.http.routing import CommitOnSuccessRoute
from app.core.logging import setup_logging
from app.core.redis import close_redis
from app.db.engine import engine_lifespan
from app.modules.auth.router import router as auth_router
from app.modules.decision.router import router as decision_router
from app.modules.masterdata.router import router as masterdata_router
from app.modules.media.router import router as media_router
from app.modules.mobile.router import router as mobile_router
from app.modules.production.router import router as production_router
from app.modules.sales.router import router as sales_router
from app.routers.health import router as health_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """应用生命周期：startup 初始化日志与连接池，shutdown 释放连接。"""
    setup_logging(
        level=settings.log_level,
        log_to_file=settings.log_to_file,
        log_dir=settings.log_dir,
    )
    async with AsyncExitStack() as stack:
        await stack.enter_async_context(engine_lifespan())
        stack.push_async_callback(close_redis)
        logger.success(
            f"服务就绪：http://{settings.api_host}:{settings.api_port}"
            f" ｜ API 前缀 {settings.api_prefix} ｜ 文档 /docs · /redoc ｜ OpenAPI /openapi.json"
        )
        yield


def create_app() -> FastAPI:
    """应用工厂：日志、数据库、中间件、异常处理、路由统一在这里装配。"""
    # 默认响应类切 orjson（决策 2026-12-14 §2.5），信封结构与序列化语义不变
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
        default_response_class=ORJSONResponse,
    )
    # 事务在响应发出前提交（见 core/routing.py）；必须在 include_router 之前设置
    app.router.route_class = CommitOnSuccessRoute

    # 请求 ID + 访问日志（内层）
    app.add_middleware(RequestContextMiddleware, header_name=settings.request_id_header)
    # 跨域（外层），并把请求 ID 暴露给前端便于排障
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[settings.request_id_header],
    )

    app.add_middleware(IdempotencyMiddleware)
    app.state.idempotency_store = get_idempotency_store()

    # 接口限流（最外层：最便宜地拒绝超额请求，决策 2026-12-14 §2.3）
    app.add_middleware(RateLimitMiddleware)
    app.state.rate_limit_store = get_rate_limit_store()

    register_exception_handlers(app)

    # 路由归属约定：routers/ 只放跨模块运维探针；业务一律进 modules/<module>/router.py
    app.include_router(health_router, prefix=settings.api_prefix)
    app.include_router(auth_router, prefix=settings.api_prefix)
    app.include_router(masterdata_router, prefix=settings.api_prefix)
    app.include_router(media_router, prefix=settings.api_prefix)
    app.include_router(production_router, prefix=settings.api_prefix)
    app.include_router(sales_router, prefix=settings.api_prefix)
    app.include_router(mobile_router, prefix=settings.api_prefix)
    app.include_router(decision_router, prefix=settings.api_prefix)
    return app


app = create_app()
