"""补丁（PUT）入参的公共空值校验。

Pydantic 的可选字段默认允许显式 null；非空列若把 null 写进 ORM，会在 flush 时才
变成 500。这里按资源的可空字段清单提前拒绝，统一回 1001。
"""

from typing import Any

from app.core.http.error_codes import VALIDATION_ERROR
from app.core.http.exceptions import BizError


def reject_null_fields(data: dict[str, Any], *, nullable: frozenset[str]) -> None:
    """拒绝可空清单之外的显式 None 字段。"""
    bad = sorted(key for key, value in data.items() if value is None and key not in nullable)
    if bad:
        raise BizError(VALIDATION_ERROR, f"以下字段不能为空：{', '.join(bad)}")
