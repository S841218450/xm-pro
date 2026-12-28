"""事务时机测试：commit 必须在响应发出之前，失败要回错误而不是 success。"""

from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from app.core.http.response import Envelope, ok
from app.core.http.routing import CommitOnSuccessRoute, make_router


class FakeSession:
    """可控的假会话：记录 commit/rollback 调用，可按需失败。"""

    def __init__(self, fail_commit: bool = False) -> None:
        self.info: dict[str, object] = {}
        self.committed = 0
        self.rolled_back = 0
        self._fail = fail_commit

    async def commit(self) -> None:
        if self._fail:
            raise RuntimeError("commit failed")
        self.committed += 1

    async def rollback(self) -> None:
        self.rolled_back += 1


def build_app(session: FakeSession) -> FastAPI:
    """与真实应用一致：业务路由是经 include_router 挂进来的子路由器。"""
    app = FastAPI()
    router = make_router()

    async def provide(request: Request) -> FakeSession:
        request.state.db_session = session
        return session

    session_dep = Annotated[FakeSession, Depends(provide)]

    @router.post("/probe", response_model=Envelope[dict])
    async def probe(s: session_dep) -> Envelope[dict]:
        return ok({"ok": True})

    @router.get("/probe-error", response_model=Envelope[dict])
    async def probe_error(s: session_dep) -> JSONResponse:
        return JSONResponse(status_code=400, content={"success": False, "code": 1001})

    app.include_router(router)
    return app


def test_commit_before_response() -> None:
    """成功路径：响应 200 时事务已提交。"""
    session = FakeSession()
    client = TestClient(build_app(session))

    response = client.post("/probe")

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert session.committed == 1


def test_commit_failure_returns_error_envelope() -> None:
    """提交失败：客户端必须收到 500 + 错误信封，不能是 success。"""
    session = FakeSession(fail_commit=True)
    client = TestClient(build_app(session), raise_server_exceptions=False)

    response = client.post("/probe")

    assert response.status_code == 500
    body = response.json()
    assert body["success"] is False
    assert body["code"] == 1000
    assert session.rolled_back == 1


def test_real_app_effective_routes_use_commit_route() -> None:
    """create_app 经 include_router 挂载的所有业务路由都必须保留提交路由类。"""
    from app.main import create_app

    app = create_app()
    contexts = []
    for route in app.router.routes:
        if hasattr(route, "effective_route_contexts"):
            contexts.extend(route.effective_route_contexts())

    assert contexts
    bad = [
        type(ctx.original_route).__name__
        for ctx in contexts
        if not isinstance(ctx.original_route, CommitOnSuccessRoute)
    ]
    assert not bad


def test_non_exception_error_status_rolls_back_without_commit() -> None:
    """非异常路径返回 4xx：也不得把事务提交掉。"""
    session = FakeSession()
    client = TestClient(build_app(session))

    response = client.get("/probe-error")

    assert response.status_code == 400
    assert session.committed == 0
    assert session.rolled_back == 1
