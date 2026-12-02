import uuid
from datetime import UTC, datetime


def utc_now() -> datetime:
    """当前 UTC 时间（带时区）。库表统一存 UTC，展示层再转本地。"""
    return datetime.now(UTC)


def new_request_id() -> str:
    """生成 32 位十六进制请求 ID，用于链路追踪。"""
    return uuid.uuid4().hex