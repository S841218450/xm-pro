"""事务时机测试：commit 必须在响应发出之前，失败要回错误而不是 success。"""

from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.testclient import TestClient

from app.core.http.response import Envelope, ok
from app.core.http.routing import CommitOnSuccessRoute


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
    app = FastAPI()
    app.router.route_class = CommitOnSuccessRoute

    async def provide(request: Request) -> FakeSession:
        request.state.db_session = session
        return session

    session_dep = Annotated[FakeSession, Depends(provide)]

    @app.post("/probe", response_model=Envelope[dict])
    async def probe(s: session_dep) -> Envelope[dict]:
        return ok({"ok": True})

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
