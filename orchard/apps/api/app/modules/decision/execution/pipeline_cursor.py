"""CURSOR/PAGE 的下一页游标解析（从 pipeline 拆出，守 600 行预警线）。"""

from __future__ import annotations

from ..collectors.base import Collector, CursorDecision, PaginationKind


def _next_cursor(
    collector: Collector, *, page_cursor: str, bodies: list[str]
) -> tuple[str | None, str | None]:
    """本页之后的 (游标, 终止原因)：CURSOR 型由采集器给，PAGE 型页码 +1。"""
    if collector.spec.pagination_kind is PaginationKind.CURSOR:
        extractor = getattr(collector, "next_cursor", None)
        if extractor is None:
            raise RuntimeError(
                f"采集器 {collector.spec.code} 声明 CURSOR 分页但未实现 next_cursor()"
            )
        result: str | CursorDecision | None = extractor(page_cursor=page_cursor, bodies=bodies)
        if isinstance(result, CursorDecision):
            return result.cursor, result.terminated_by
        return result, None
    try:
        return str(int(page_cursor) + 1), None
    except ValueError as exc:
        raise RuntimeError(
            f"采集器 {collector.spec.code} 为非 CURSOR 分页，但游标不是页码：{page_cursor!r}"
        ) from exc


