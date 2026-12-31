"""采集管线的错误类型（从 pipeline 拆出，守 600 行预警线）。"""

from __future__ import annotations

from typing import Any

from .failures import FailureKind


class PageFetchFailed(RuntimeError):
    """某关键词一页都没成功：上抛走队列原有重试，不落 partial_failed。"""

    def __init__(self, failures: list[dict[str, Any]]) -> None:
        last = failures[-1]
        kind = last.get("failure_kind", "")
        message = f"页抓取全部失败（{len(failures)} 页）：{kind} {last.get('message', '')}"
        super().__init__(message)
        self.failure_kind: FailureKind | None = FailureKind(kind) if kind else None


