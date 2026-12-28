"""路由类：在响应发出之前提交事务。

背景：FastAPI 的 yield 依赖在**响应已发送之后**才执行收尾（0.106+），
若把 commit 放在那里，提交失败时客户端已收到 success 信封（静默丢数据）。
因此这里在 handler 返回后、响应发出前提交；失败则换成 500 信封。

例外：response.status_code >= 400（含业务错误 200 之外的状态码）不提交，
由依赖收尾统一 rollback。
"""

from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from loguru import logger

from app.core.http.error_codes import GENERIC_ERROR


class CommitOnSuccessRoute(APIRoute):
    """成功响应发出前提交数据库事务。"""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        original = super().get_route_handler()

        async def handler(request: Request) -> Response:
            response = await original(request)
            session = getattr(request.state, "db_session", None)
            if session is None or session.info.get("committed"):
                return response
            if response.status_code >= 400:
                # 非异常路径返回的错误响应也不得提交；由依赖收尾跳过 commit。
                await session.rollback()
                session.info["skip_commit"] = True
                return response
            try:
                await session.commit()
            except Exception as exc:  # 提交失败必须让客户端知道，不能回 success
                logger.opt(exception=exc).error("事务提交失败")
                await session.rollback()
                session.info["skip_commit"] = True
                return JSONResponse(
                    status_code=500,
                    content={
                        "success": False,
                        "code": GENERIC_ERROR,
                        "data": None,
                        "msg": "服务器内部错误",
                    },
                )
            session.info["committed"] = True
            return response

        return handler


def make_router(**kwargs: Any) -> APIRouter:
    """构造默认使用 CommitOnSuccessRoute 的业务路由器。

    FastAPI 的 include_router 不会继承 app.router.route_class，所有 APIRouter
    必须自己声明 route_class；统一经此函数创建，避免提交退回响应之后。
    """
    kwargs.setdefault("route_class", CommitOnSuccessRoute)
    return APIRouter(**kwargs)
