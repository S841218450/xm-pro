"""C6 请求级诊断：落 job_event 的有界事件（request_started 等三种）。

每 run 上限 64 条；URL 只留 host 与 path 的 sha256 前缀，不落 query/路径原文。
"""

from __future__ import annotations

import hashlib
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.system import queue

TRACE_LIMIT = 64
TRACE_STAGES = ("request_started", "response_classified", "parse_completed")


def url_diag(url: str) -> dict[str, str]:
    """URL 脱敏：host 明文 + path_sha256 前缀（不落 query）。"""
    parts = urlsplit(url)
    path = parts.path or "/"
    return {
        "host": parts.hostname or "",
        "path_sha256": hashlib.sha256(path.encode()).hexdigest()[:16],
    }


class TraceRecorder:
    """按 run 限量的诊断事件记录器（超限静默丢弃，不阻塞主链）。"""

    def __init__(
        self, session: AsyncSession, run_id: str, *, limit: int = TRACE_LIMIT
    ) -> None:
        self._session = session
        self._run_id = run_id
        self._limit = limit
        self.used = 0

    async def record(self, stage: str, message: str, payload: dict[str, Any]) -> None:
        """记一条诊断事件；到上限后直接返回。"""
        if self.used >= self._limit:
            return
        self.used += 1
        await queue.add_event(self._session, self._run_id, stage, message, payload=payload)
