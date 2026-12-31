"""公共采集流程（模板方法）：采集器只提供「抓什么 + 是否翻页」。

流程职责（见[采集链路与 PG 队列](../../../../docs/决策/2026-12-10-采集链路与PG队列.md) §11）：
run 生命周期 → 关键词顺序执行 → 分页循环 → 随机停顿 → 指纹/去重/过滤 →
统计四项 → 终态回写 + `job_event` 埋点。采集器不参与重试、限速与埋点。

外部依赖（抓取/解析/时钟/停顿）全部注入，测试用假实现即可跑完整链路，
不连网络、不睡真实时间。
"""

from __future__ import annotations

import random
from collections.abc import Awaitable, Callable
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.utils import utc_now
from app.modules.system import queue
from app.modules.system.models import (
    JOB_CANCELED,
    JOB_PARTIAL_FAILED,
    JOB_SUCCEEDED,
    JobRun,
)

from . import repo
from .collectors.base import (
    PACING,
    Collector,
    CollectorType,
    DedupeKind,
    FetchTarget,
    PaginationKind,
    RiskLevel,
)
from .execution.failures import FailureKind
from .execution.http_fetcher import FetchBlocked, FetchError
from .execution.request import prepare_target
from .filters import FilterDecision, UserRule, apply_builtin_filters, apply_user_rules
from .fingerprint import FINGERPRINT_ALGO, fingerprint_for
from .models import (
    CollectBaseItem,
    CollectKeyword,
    CollectRawItem,
    CollectSubtask,
    GoodsPriceSnapshot,
)
from .ops.settings import is_enabled

KEYWORD_SUCCEEDED = "succeeded"
KEYWORD_RUNNING = "running"
KEYWORD_PENDING = "pending"
# 单页最多补抓多少条详情：列表页一般 20 条，超出的留给下一轮（防止一次 run 打爆目标站）
DETAIL_LIMIT_PER_PAGE = 20
# 连续返回同一游标的次数阈值（CURSOR 型）：达到即判平台未明示翻完、保守终止
CURSOR_STALL_THRESHOLD = 2


class PageFetchFailed(RuntimeError):
    """某关键词一页都没成功：上抛走队列原有重试，不落 partial_failed。"""

    def __init__(self, failures: list[dict[str, Any]]) -> None:
        last = failures[-1]
        kind = last.get("failure_kind", "")
        message = f"页抓取全部失败（{len(failures)} 页）：{kind} {last.get('message', '')}"
        super().__init__(message)
        self.failure_kind: FailureKind | None = FailureKind(kind) if kind else None


@dataclass(frozen=True)
class ParsedItem:
    """解析结果的一条记录（由采集器/解析器产出）。"""

    source_url: str
    title: str
    summary: str | None = None
    author: str | None = None
    published_at: datetime | None = None
    source_name: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)


class Fetcher(Protocol):
    """抓取实现：生产是 HTTP/浏览器，测试是内存桩。"""

    async def fetch(self, target: FetchTarget) -> str: ...


class Parser(Protocol):
    """解析实现：生产是 packages/extractor 的 JS 函数（经 Node 桥），测试是内存桩。

    异步是必须的：Node 桥走子进程，不能阻塞事件循环。
    """

    async def parse(self, *, parser_key: str, html: str, url: str) -> list[ParsedItem]: ...


@dataclass(frozen=True)
class ExecuteContext:
    fetcher: Fetcher
    parser: Parser
    sleep: Callable[[float], Awaitable[None]]
    now: Callable[[], datetime] = utc_now


async def execute_run(
    session: AsyncSession,
    run: JobRun,
    collector: Collector,
    ctx: ExecuteContext,
) -> dict[str, Any]:
    """执行一次采集 run，返回并回写四项统计。"""
    subtask_id = str(run.payload.get("subtask_id", ""))
    subtask = await session.get(CollectSubtask, subtask_id)
    if subtask is None:
        raise RuntimeError(f"子任务不存在：{subtask_id}")

    pacing = PACING[RiskLevel(subtask.risk_level)]
    rules = await _load_user_rules(session)
    await queue.add_event(
        session,
        run.id,
        "start",
        f"开始执行 {subtask.collector_code}",
        payload={"subtask": subtask.id},
    )

    stats: dict[str, Any] = {
        "fetched": 0,
        "new": 0,
        "duplicate": 0,
        "filtered": 0,
        "persisted": 0,
        "empty_pages": 0,
        "pages_ok": 0,
        "failed_pages": [],
        "terminated_by": "completed",
    }

    timeout_seconds = collector.spec.timeout_seconds
    deadline = (
        ctx.now() + timedelta(seconds=timeout_seconds) if timeout_seconds > 0 else None
    )

    is_list = collector.spec.collector_type is CollectorType.HTTP_LIST
    keyword_rows = (
        [await _ensure_list_cursor(session, run, subtask)]
        if is_list
        else await _ensure_keywords(session, run, subtask)
    )

    for keyword_row in keyword_rows:
        if keyword_row.status in (KEYWORD_SUCCEEDED, "canceled"):
            continue
        keyword_row.status = KEYWORD_RUNNING
        await session.flush()

        failed_before = len(stats["failed_pages"])
        ok_before = stats["pages_ok"]

        terminated = await _run_pages(
            session=session,
            run=run,
            subtask=subtask,
            keyword_row=keyword_row,
            collector=collector,
            ctx=ctx,
            pacing=pacing,
            stats=stats,
            deadline=deadline,
            match_keywords=subtask.keywords if is_list else None,
            rules=rules,
        )
        label = keyword_row.keyword if not is_list else "列表页"

        if terminated in ("deadline", "disabled"):
            # 截断：本关键词不再继续，余下关键词留给下一轮调度
            keyword_row.status = "canceled"
            await session.flush()
            stats["terminated_by"] = terminated
            await queue.add_event(
                session,
                run.id,
                "keyword_done",
                f"{label}中断（{terminated}）",
                level="warning",
                payload={"keyword": keyword_row.keyword, "terminated_by": terminated},
            )
            break

        if len(stats["failed_pages"]) > failed_before and stats["pages_ok"] == ok_before:
            # 本关键词全页失败：不标完成、不落 partial，留待队列重试从原游标继续
            run.stats = deepcopy(stats)
            await session.flush()
            raise PageFetchFailed(stats["failed_pages"][failed_before:])

        keyword_row.status = KEYWORD_SUCCEEDED
        await session.flush()
        await queue.add_event(
            session,
            run.id,
            "keyword_done",
            f"{label}结束（{terminated}）",
            payload={"keyword": keyword_row.keyword, "terminated_by": terminated},
        )
        stats["terminated_by"] = terminated

    status = JOB_SUCCEEDED
    if stats["terminated_by"] == "disabled":
        status = JOB_CANCELED
    elif stats["failed_pages"]:
        status = JOB_PARTIAL_FAILED

    await queue.finish(
        session,
        run.id,
        status=status,
        stats=stats,
        error="采集已关闭" if status == JOB_CANCELED else None,
    )
    if status == JOB_CANCELED:
        await queue.add_event(
            session, run.id, "finish", "采集已关闭，取消本轮", level="warning", payload=stats
        )
    elif status == JOB_PARTIAL_FAILED:
        await queue.add_event(
            session,
            run.id,
            "finish",
            f"部分成功：{len(stats['failed_pages'])} 页失败",
            level="warning",
            payload=stats,
        )
    else:
        await queue.add_event(session, run.id, "finish", "采集完成", payload=stats)
    return stats


async def _load_user_rules(session: AsyncSession) -> list[UserRule]:
    """用户过滤规则快照（每轮 run 加载一次，跑批内不改口径）。"""
    rows = await repo.list_enabled_rules(session)
    return [
        (
            row.rule_code,
            tuple(str(word) for word in (row.params or {}).get("words", [])),
            row.version,
        )
        for row in rows
    ]


async def _ensure_keywords(
    session: AsyncSession, run: JobRun, subtask: CollectSubtask
) -> list[CollectKeyword]:
    """断点续跑：已有关键词行就沿用（含分页游标），否则按计划生成。"""
    rows = list(
        (
            await session.scalars(
                select(CollectKeyword)
                .where(CollectKeyword.run_id == run.id)
                .order_by(CollectKeyword.seq)
            )
        ).all()
    )
    existing = {row.keyword for row in rows}
    for seq, keyword in enumerate(subtask.keywords):
        if keyword in existing:
            continue  # 断点续跑：已有行（含分页游标）沿用
        session.add(
            CollectKeyword(
                run_id=run.id,
                subtask_id=subtask.id,
                keyword=keyword,
                seq=seq,
                status=KEYWORD_PENDING,
                page_cursor="1",
            )
        )
    if not rows:
        await session.flush()
    else:
        await session.flush()
    return list(
        (
            await session.scalars(
                select(CollectKeyword)
                .where(CollectKeyword.run_id == run.id)
                .order_by(CollectKeyword.seq)
            )
        ).all()
    )


async def _run_pages(
    *,
    session: AsyncSession,
    run: JobRun,
    subtask: CollectSubtask,
    keyword_row: CollectKeyword,
    collector: Collector,
    ctx: ExecuteContext,
    pacing: Any,
    stats: dict[str, Any],
    deadline: datetime | None = None,
    match_keywords: list[str] | None = None,
    rules: list[UserRule] | None = None,
) -> str:
    """分页循环（关键词型或列表型共用），返回终止原因。

    游标是不透明字符串：PAGE 型页码、CURSOR 型平台游标；页数另计 pages_fetched。
    每页边界先查墙钟与一键关停；非风控页失败记 failed_pages 后（仅 PAGE 型）继续。
    """
    cursor = keyword_row.page_cursor
    stalled = 0
    while True:
        if deadline is not None and ctx.now() >= deadline:
            return "deadline"
        if not await is_enabled(session, collector.spec.code):
            return "disabled"

        targets = await collector.build_targets(
            keyword=keyword_row.keyword,
            page_cursor=cursor,
            params=subtask.params,
        )
        if not targets:
            return "no_target"

        items: list[ParsedItem] = []
        bodies: list[str] = []
        page_error: FetchError | None = None
        try:
            for target in targets:
                html = await ctx.fetcher.fetch(await prepare_target(target, ctx.fetcher))
                bodies.append(html)
                parsed = await ctx.parser.parse(
                    parser_key=collector.spec.parser_key, html=html, url=target.url
                )
                if collector.spec.detail_parser_key and parsed:
                    # 先按关键词筛掉无关条目再补抓详情：地方监测一页 50 条里可能只有 1~2 条本地，
                    # 逐条补抓既慢又不礼貌（关键词过滤在落库阶段还会再跑一遍，计数不受影响）。
                    parsed = await _enrich_details(
                        parsed,
                        collector.spec.detail_parser_key,
                        ctx,
                        pacing,
                        keywords=match_keywords,
                    )
                items.extend(parsed)
        except FetchBlocked:
            raise  # 风控类：交 jobs 层冷却 / 人工 hold
        except FetchError as exc:
            page_error = exc

        page_no = keyword_row.pages_fetched + 1
        label = "列表页" if keyword_row.keyword == "*" else f"「{keyword_row.keyword}」"

        if page_error is not None:
            failed = {
                "page": page_no,
                "page_cursor": cursor,
                "failure_kind": page_error.failure_kind.value,
                "status": page_error.status,
                "message": str(page_error)[:200],
            }
            stats["failed_pages"].append(failed)
            await queue.add_event(
                session,
                run.id,
                "page_failed",
                f"{label} 第 {page_no} 页抓取失败（{page_error.failure_kind.value}）：{page_error}",
                level="warning",
                payload=failed,
            )
            if collector.spec.pagination_kind is PaginationKind.CURSOR or (
                page_error.failure_kind is not FailureKind.PROVIDER_TEMPORARY
            ):
                # CURSOR 拿不到下一页游标；http_error 多半是列表到头/参数失效，不再继续
                return "no_next"
            keyword_row.pages_fetched += 1
            await session.flush()
            run.stats = deepcopy(stats)
            await session.flush()
            if keyword_row.pages_fetched >= subtask.max_pages_per_keyword:
                return "max_pages"
            next_cursor = _next_cursor(collector, page_cursor=cursor, bodies=[])
            if next_cursor is None:
                return "no_next"
            keyword_row.page_cursor = next_cursor
            cursor = next_cursor
            await session.flush()
            await ctx.sleep(_pause_seconds(pacing))
            continue
        await queue.add_event(
            session,
            run.id,
            "fetch_page",
            f"{label} 第 {page_no} 页：{len(items)} 条",
            payload={
                "keyword": keyword_row.keyword,
                "page": page_no,
                "page_cursor": cursor,
                "items": len(items),
            },
        )
        stats["pages_ok"] += 1
        if not items:
            # 抓到页面但 0 条：可能是真的没更新，也可能是选择器失效/反爬空壳。
            # 这里只如实计数，是否熔断由 jobs 层按「连续空轮次」判定。
            stats["empty_pages"] += 1
            return "empty_page"

        new_count, filtered_count, duplicate_count = await _persist_items(
            session=session,
            run=run,
            subtask=subtask,
            keyword_row=keyword_row,
            collector=collector,
            items=items,
            now=ctx.now(),
            match_keywords=match_keywords,
            rules=rules,
        )
        stats["fetched"] += len(items)
        stats["new"] += new_count
        stats["duplicate"] += duplicate_count
        stats["filtered"] += filtered_count
        stats["persisted"] += new_count
        keyword_row.fetched_count += len(items)
        keyword_row.pages_fetched += 1
        await session.flush()
        # 运行中进度：每页回写 stats，轮询接口/详情抽屉在跑批期间也能看到计数
        run.stats = deepcopy(stats)
        await session.flush()

        if subtask.daily_item_cap and stats["fetched"] >= subtask.daily_item_cap:
            return "daily_cap"
        if keyword_row.pages_fetched >= subtask.max_pages_per_keyword:
            return "max_pages"

        next_cursor = _next_cursor(collector, page_cursor=cursor, bodies=bodies)
        if next_cursor is None:
            return "no_next"
        if next_cursor == cursor:
            stalled += 1
            if stalled >= CURSOR_STALL_THRESHOLD:
                return "cursor_stalled"
        else:
            stalled = 0
        keyword_row.page_cursor = next_cursor
        cursor = next_cursor
        await session.flush()

        # 重复率只看「指纹已存在」的条数：被关键词/规则过滤掉的不算重复，
        # 否则一个关键词不命中的页面会让翻页立刻停在第 1 页。
        repeat_ratio = duplicate_count * 100 // max(len(items), 1)
        if repeat_ratio >= subtask.stop_on_repeat_ratio:
            return "repeat_ratio"
        if not collector.has_next(
            page_cursor=cursor,
            page_item_count=len(items),
            new_item_count=new_count,
        ):
            return "no_next"

        await ctx.sleep(_pause_seconds(pacing))


def _next_cursor(collector: Collector, *, page_cursor: str, bodies: list[str]) -> str | None:
    """本页之后的游标：CURSOR 型交采集器从响应里取，PAGE 型页码 +1。"""
    if collector.spec.pagination_kind is PaginationKind.CURSOR:
        extractor = getattr(collector, "next_cursor", None)
        if extractor is None:
            raise RuntimeError(
                f"采集器 {collector.spec.code} 声明 CURSOR 分页但未实现 next_cursor()"
            )
        result: str | None = extractor(page_cursor=page_cursor, bodies=bodies)
        return result
    try:
        return str(int(page_cursor) + 1)
    except ValueError as exc:
        raise RuntimeError(
            f"采集器 {collector.spec.code} 为非 CURSOR 分页，但游标不是页码：{page_cursor!r}"
        ) from exc


async def _persist_items(
    *,
    session: AsyncSession,
    run: JobRun,
    subtask: CollectSubtask,
    keyword_row: CollectKeyword,
    collector: Collector,
    items: list[ParsedItem],
    now: datetime,
    match_keywords: list[str] | None = None,
    rules: list[UserRule] | None = None,
) -> tuple[int, int, int]:
    """落 raw + 关键词过滤 + 去重入基底；返回 (新增, 被过滤, 重复)。

    去重键按页批量取一次，item 循环内不查库：基底按指纹 IN 查询，价格按
    `source + sample_at IN` 查询；页内重复用内存集合判定。
    """
    info_type = collector.spec.info_type
    is_sample = collector.spec.dedupe_kind is DedupeKind.SAMPLE
    prepared: list[tuple[CollectRawItem, ParsedItem, str, FilterDecision]] = []

    for item in items:
        fingerprint = fingerprint_for(
            source_url=item.source_url,
            title=item.title,
            source_name=item.source_name,
            published_at=item.published_at,
        )
        if match_keywords and not _matches_keywords(item, match_keywords):
            decision = FilterDecision("keyword_miss", "未命中任一关键词")
        else:
            decision = apply_builtin_filters(
                title=item.title,
                summary=item.summary,
                published_at=item.published_at,
                now=now,
            )
            if not decision.filtered and rules:
                decision = apply_user_rules(
                    title=item.title, summary=item.summary, rules=rules
                )
        raw = CollectRawItem(
            run_id=run.id,
            keyword_id=keyword_row.id,
            subtask_id=subtask.id,
            source_url=item.source_url,
            payload={
                "title": item.title,
                "summary": item.summary,
                "author": item.author,
                "published_at": item.published_at.isoformat() if item.published_at else None,
                "source_name": item.source_name,
                **item.extra,
            },
            fingerprint=fingerprint,
            fingerprint_algo=FINGERPRINT_ALGO,
            fetched_at=now,
            filtered_by=decision.tag,
        )
        session.add(raw)
        prepared.append((raw, item, fingerprint, decision))

    price_parts: dict[int, tuple[str, str, str, datetime, Decimal]] = {}
    known_base: set[str] = set()
    known_price: set[tuple[str, str, str, str]] = set()
    if is_sample:
        for index, (_raw, item, _fingerprint, decision) in enumerate(prepared):
            if decision.filtered:
                continue
            parts = _price_values(collector.spec.price_category, item)
            if parts is not None:
                price_parts[index] = parts
        existing = await repo.existing_price_keys(
            session,
            source=collector.spec.code,
            sample_ats=[parts[3] for parts in price_parts.values()],
        )
        known_price = {_price_key(*row) for row in existing}
    else:
        fingerprints = [fp for _raw, _item, fp, decision in prepared if not decision.filtered]
        known_base = await repo.existing_fingerprints(
            session, subtask_id=subtask.id, fingerprints=fingerprints
        )
        if known_base:
            await repo.touch_base_items(
                session, subtask_id=subtask.id, fingerprints=list(known_base), now=now
            )

    new_count = 0
    filtered_count = 0
    duplicate_count = 0
    for index, (raw, item, fingerprint, decision) in enumerate(prepared):
        if decision.filtered:
            filtered_count += 1
            continue
        if is_sample:
            parts = price_parts.get(index)
            if parts is None:
                raw.filtered_by = "price_incomplete@1"
                filtered_count += 1
                continue
            category, region, variety, sample_at, price = parts
            key = _price_key(category, region, variety, sample_at)
            if key in known_price:
                duplicate_count += 1
                continue
            session.add(
                GoodsPriceSnapshot(
                    source=collector.spec.code,
                    category=category,
                    region=region,
                    variety=variety,
                    price=price,
                    unit=str(item.extra.get("unit") or "元/斤"),
                    sample_at=sample_at,
                    source_url=item.source_url,
                    raw={**item.extra, "fingerprint": fingerprint},
                )
            )
            known_price.add(key)
            new_count += 1
            continue
        if fingerprint in known_base:
            duplicate_count += 1
            continue
        session.add(
            CollectBaseItem(
                subtask_id=subtask.id,
                fingerprint=fingerprint,
                info_type=info_type,
                title=item.title,
                author=item.author,
                published_at=item.published_at,
                summary=item.summary,
                source_url=item.source_url,
                first_seen_at=now,
                last_seen_at=now,
            )
        )
        known_base.add(fingerprint)
        new_count += 1

    await session.flush()
    return new_count, filtered_count, duplicate_count


def _price_values(
    default_category: str, item: ParsedItem
) -> tuple[str, str, str, datetime, Decimal] | None:
    """取价格唯一键字段；缺字段返回 None（计入 price_incomplete 过滤）。"""
    region = str(item.extra.get("region") or "").strip()
    variety = str(item.extra.get("variety") or "").strip()
    category = str(item.extra.get("category") or default_category)
    sample_at = item.published_at
    try:
        price = Decimal(str(item.extra.get("price")))
    except (InvalidOperation, TypeError, ValueError):
        return None
    if not region or not variety or sample_at is None:
        return None
    return category, region, variety, sample_at, price


def _price_key(
    category: str, region: str, variety: str, sample_at: datetime
) -> tuple[str, str, str, str]:
    """价格去重键：时区统一为 UTC ISO，兼容 SQLite 回的无时区值。"""
    if sample_at.tzinfo is None:
        sample_at = sample_at.replace(tzinfo=UTC)
    return category, region, variety, sample_at.astimezone(UTC).isoformat()


def _pause_seconds(pacing: Any) -> float:
    """关键词间随机停顿（档位下限到上限）。"""
    return float(random.randint(pacing.key_pause_min_seconds, pacing.key_pause_max_seconds))


async def _ensure_list_cursor(
    session: AsyncSession, run: JobRun, subtask: CollectSubtask
) -> CollectKeyword:
    """列表型采集器：用一行伪关键词承载分页游标（关键词只做过滤，不驱动请求）。"""
    row = (
        await session.scalars(
            select(CollectKeyword).where(
                CollectKeyword.run_id == run.id, CollectKeyword.keyword == "*"
            )
        )
    ).first()
    if row is not None:
        return row
    row = CollectKeyword(
        run_id=run.id,
        subtask_id=subtask.id,
        keyword="*",
        seq=0,
        status=KEYWORD_PENDING,
        page_cursor="1",
    )
    session.add(row)
    await session.flush()
    return row


def _matches_keywords(item: ParsedItem, keywords: list[str]) -> bool:
    haystack = f"{item.title} {item.summary or ''}"
    return any(keyword in haystack for keyword in keywords)


async def _enrich_details(
    items: list[ParsedItem],
    detail_parser_key: str,
    ctx: ExecuteContext,
    pacing: Any,
    keywords: list[str] | None = None,
) -> list[ParsedItem]:
    """两段式补抓：列表条目缺价格等字段时逐条抓详情并合并（可扇出多条）。

    只补抓命中 `keywords` 的条目，单页上限 `DETAIL_LIMIT_PER_PAGE`；单条失败保留
    列表数据，`FetchBlocked` 必须上抛以触发平台冷却。
    """
    enriched: list[ParsedItem] = []
    fetched = 0
    for item in items:
        if not item.source_url or fetched >= DETAIL_LIMIT_PER_PAGE:
            enriched.append(item)
            continue
        if keywords and not _matches_keywords(item, keywords):
            enriched.append(item)
            continue
        fetched += 1
        try:
            html = await ctx.fetcher.fetch(FetchTarget(url=item.source_url))
            detail_items = await ctx.parser.parse(
                parser_key=detail_parser_key, html=html, url=item.source_url
            )
        except Exception as exc:
            if _is_blocked(exc):
                raise
            enriched.append(item)
            continue
        if detail_items:
            enriched.extend(_merge_detail(item, detail) for detail in detail_items)
        else:
            enriched.append(item)
        await ctx.sleep(_pause_seconds(pacing))
    return enriched


def _merge_detail(item: ParsedItem, detail: ParsedItem | None) -> ParsedItem:
    """详情字段覆盖列表字段（详情的价格/摘要更准），缺的沿用列表值。"""
    if detail is None:
        return item
    return ParsedItem(
        source_url=detail.source_url or item.source_url,
        title=detail.title or item.title,
        summary=detail.summary or item.summary,
        author=detail.author or item.author,
        published_at=detail.published_at or item.published_at,
        source_name=detail.source_name or item.source_name,
        extra={**item.extra, **detail.extra},
    )


def _is_blocked(exc: Exception) -> bool:
    """判断是否为「被目标站拒绝」（风控类，交 jobs 层冷却 / 人工 hold）。"""
    return isinstance(exc, FetchBlocked)
