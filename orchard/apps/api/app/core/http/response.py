from pydantic import BaseModel


class Envelope[T](BaseModel):
    """统一响应信封：{success, code, data, msg}。"""

    success: bool = True
    code: int = 0
    data: T | None = None
    msg: str = "ok"


def ok[T](data: T, msg: str = "ok") -> Envelope[T]:
    """成功信封快捷构造。"""
    return Envelope[T](data=data, msg=msg)