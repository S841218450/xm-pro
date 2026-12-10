"""模块内共享的业务错误构造。"""

from app.core.error_codes import MD_NOT_FOUND
from app.core.exceptions import BizError


def not_found(entity: str) -> BizError:
    return BizError(MD_NOT_FOUND, f"{entity}不存在或已删除")
