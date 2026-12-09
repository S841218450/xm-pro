"""日志：loguru JSON 输出到 stdout，Docker 轮转由外部管理。"""

import sys

from loguru import logger

from app.core.config import get_settings


def setup_logging() -> None:
    settings = get_settings()
    logger.remove()
    logger.add(
        sys.stdout,
        level=settings.log_level,
        serialize=True,  # JSON 行，便于采集
        backtrace=False,
        diagnose=False,  # 不打印变量值，防敏感信息泄漏
    )
