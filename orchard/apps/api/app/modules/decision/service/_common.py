"""采集模块服务层共享：DTO 组装与子任务构建。"""

from __future__ import annotations

from typing import Any, cast

from app.core.http.error_codes import COLLECT_COLLECTOR_NOT_FOUND
from app.core.http.exceptions import BizError
from app.modules.system.models import JobRun

from ..collectors import TARGET_KIND_LABELS, get_collector, validate_subtask
from ..collectors.base import pacing_for
from ..models import CollectPlan, CollectSubtask
from ..schemas import (
    CollectorOut,
    EventOut,
    PacingOut,
    PlanDetailOut,
    PlanOut,
    RunDetailOut,
    RunOut,
    SubTaskIn,
    SubTaskOut,
)


def pacing_out(spec: Any) -> PacingOut:
    return PacingOut(**pacing_for(spec).model_dump())


def collector_out(spec: Any) -> CollectorOut:
    return CollectorOut(
        code=spec.code,
        name=spec.name,
        target_kind=spec.target_kind.value,
        target_kind_label=TARGET_KIND_LABELS[spec.target_kind],
        collector_type=spec.collector_type.value,
        risk_level=spec.risk_level.value,
        pagination_kind=spec.pagination_kind.value,
        dedupe_kind=spec.dedupe_kind.value,
        available_fields=list(spec.available_fields),
        required_fields=list(spec.required_fields),
        default_params=dict(spec.default_params),
        params_schema=spec.params_schema.model_json_schema(),
        param_ui=dict(spec.param_ui),
        requires_browser=spec.requires_browser,
        requires_credential=spec.requires_credential,
        job_interval_seconds=spec.job_interval_seconds,
        pacing=pacing_out(spec),
        enabled=spec.enabled,
        notes=spec.notes,
    )


def plan_out(plan: CollectPlan, subtask_count: int) -> PlanOut:
    """列表用：只填表格需要的字段。"""
    return PlanOut(
        id=plan.id,
        name=plan.name,
        mode=plan.mode,
        enabled=plan.enabled,
        target_kind=plan.target_kind,
        window_from=plan.window_from,
        window_to=plan.window_to,
        subtask_count=subtask_count,
        updated_at=plan.updated_at,
    )


def plan_detail_out(
    plan: CollectPlan, subtasks: list[SubTaskOut]
) -> PlanDetailOut:
    """详情用：列表字段 + 全量业务字段。"""
    return PlanDetailOut(
        **plan_out(plan, len(subtasks)).model_dump(),
        interval_seconds=plan.interval_seconds,
        retry_cap=plan.retry_cap,
        skip_probability=plan.skip_probability,
        remark=plan.remark,
        target_intent=plan.target_intent,
        created_at=plan.created_at,
        subtasks=subtasks,
    )


def subtask_out(subtask: CollectSubtask) -> SubTaskOut:
    spec = get_collector(subtask.collector_code)
    return SubTaskOut(
        id=subtask.id,
        collector_code=subtask.collector_code,
        collector_name=spec.name if spec else subtask.collector_code,
        collector_type=subtask.collector_type,
        risk_level=subtask.risk_level,
        enabled=subtask.enabled,
        keywords=list(subtask.keywords),
        params=dict(subtask.params),
        fields=list(subtask.fields),
        page_size=subtask.page_size,
        max_pages_per_keyword=subtask.max_pages_per_keyword,
        daily_item_cap=subtask.daily_item_cap,
        watermark_from=subtask.watermark_from,
        watermark_to=subtask.watermark_to,
    )


def build_subtask(plan_id: str, payload: SubTaskIn) -> CollectSubtask:
    """校验通过后建行；同一计划内采集器不得重复（由调用方判重）。"""
    config = validate_subtask(
        collector_code=payload.collector_code,
        params=payload.params,
        fields=payload.fields,
        keywords=payload.keywords,
        risk_override=payload.risk_override,
        daily_item_cap=payload.daily_item_cap,
    )
    return CollectSubtask(
        plan_id=plan_id,
        collector_code=config.collector_code,
        collector_type=config.collector_type.value,
        risk_level=config.risk_level.value,
        enabled=True,
        keywords=payload.keywords,
        params=config.params,
        fields=config.fields,
        spec_version=config.spec_version,
        risk_override=payload.risk_override,
        page_size=int(cast(int, config.params.get("page_size", 20))),
        max_pages_per_keyword=payload.max_pages_per_keyword,
        daily_item_cap=config.daily_item_cap,
    )


def run_out(run: JobRun) -> RunOut:
    """列表用：只填列表列。"""
    return RunOut(
        id=run.id,
        status=run.status,
        scope_key=run.scope_key,
        attempts=run.attempts,
        error=run.error,
        stats=run.stats,
        created_at=run.created_at,
        finished_at=run.finished_at,
    )


def run_detail_out(run: JobRun, events: list[EventOut]) -> RunDetailOut:
    """详情用：列表列 + 明细字段 + 事件。"""
    return RunDetailOut(
        **run_out(run).model_dump(),
        type=run.type,
        subtask_id=str(run.payload.get("subtask_id", "")) or None,
        started_at=run.started_at,
        events=events,
    )


def assert_collector(code: str) -> None:
    if get_collector(code) is None:
        raise BizError(COLLECT_COLLECTOR_NOT_FOUND, f"采集器不存在：{code}")
