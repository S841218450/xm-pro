"""全局异常处理器与信封输出的行为测试（不依赖数据库）。"""

from fastapi import APIRouter
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.http.error_codes import HTTP_ERROR, NOT_FOUND
from app.core.http.exceptions import BizError
from app.core.http.response import ok
from app.main import app

# 临时挂一个业务路由，覆盖 BizError / 参数校验 / 未预期异常三条出口
_probe = APIRouter(prefix="/api/__probe__", tags=["probe"])


class EchoIn(BaseModel):
    name: str


@_probe.get("/biz-error")
async def biz_error() -> None:
    raise BizError(1201, "品种已存在")


@_probe.post("/validate")
async def validate(body: EchoIn) -> dict:
    return {"name": body.name}


@_probe.get("/boom")
async def boom() -> None:
    raise RuntimeError("unexpected")


@_probe.get("/ok")
async def ok_route() -> dict:
    return ok({"a": 1}).model_dump()


app.include_router(_probe)
client = TestClient(app, raise_server_exceptions=False)


def test_biz_error_returns_envelope() -> None:
    response = client.get("/api/__probe__/biz-error")

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is False
    assert body["code"] == 1201
    assert body["msg"] == "品种已存在"
    assert body["data"] is None


def test_validation_error_returns_envelope() -> None:
    response = client.post("/api/__probe__/validate", json={"nope": 1})

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is False
    assert body["code"] == 1001
    assert body["msg"] == "参数校验失败"
    assert isinstance(body["data"], list)
    assert body["data"][0]["msg"] is not None


def test_unhandled_error_returns_envelope() -> None:
    response = client.get("/api/__probe__/boom")

    assert response.status_code == 500
    body = response.json()
    assert body["success"] is False
    assert body["code"] == 1000
    assert body["msg"] == "服务器内部错误"
    assert body["data"] is None


def test_ok_route_returns_envelope() -> None:
    response = client.get("/api/__probe__/ok")

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["code"] == 0
    assert body["data"] == {"a": 1}
    assert body["msg"] == "ok"


def test_route_not_found_maps_to_business_code() -> None:
    """路由不存在：HTTP 404 + 业务码 1004（禁止把 HTTP 状态码当 code）。"""
    response = client.get("/api/__probe__/no-such-route")

    assert response.status_code == 404
    body = response.json()
    assert body["success"] is False
    assert body["code"] == NOT_FOUND
    assert body["code"] != 404


def test_http_error_maps_to_generic_http_code() -> None:
    """其他 HTTP 层错误：HTTP 状态码保留，业务码落 1005。"""
    response = client.delete("/api/__probe__/validate")

    assert response.status_code == 405
    body = response.json()
    assert body["code"] == HTTP_ERROR
