from contextvars import ContextVar

# 请求级共享上下文：中间件写入，logging/exceptions/业务读出。
# 归属说明：contextvar 是共享原语，放这里避免 middleware 成为公共依赖点。
request_id_var: ContextVar[str] = ContextVar("request_id", default="-")


def get_request_id() -> str:
    """读取当前请求 ID（无请求上下文时返回 "-"）。"""
    return request_id_var.get()
