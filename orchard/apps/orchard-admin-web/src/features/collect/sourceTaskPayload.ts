/** 采集新建向导的纯函数：参数收敛、校验与计划载荷组装（与组件解耦，便于单测）。 */

import { isEmptyParam } from "@/features/insight/collect-plans/planFormHelpers";
import type {
  CollectorOut,
  CollectorParams,
  PlanIn,
  PlanMode,
} from "@/features/insight/collect-plans/types";

import { ALL_TARGET, mergeKeywords, type DraftSubtask, type TargetConfig } from "./sourceTaskMeta";

/** 只收 string / number / string[] 参数值（与后端 params_schema 对齐）。 */
export function toCollectorParams(raw: Record<string, unknown>): CollectorParams {
  const out: CollectorParams = {};
  for (const [field, value] of Object.entries(raw)) {
    if (typeof value === "string" || typeof value === "number") {
      out[field] = value;
    } else if (Array.isArray(value) && value.every((item) => typeof item === "string")) {
      out[field] = value as string[];
    }
  }
  return out;
}

export interface DraftCheckInput {
  mode: PlanMode;
  intervalMinutes: number;
  windowFrom: string;
  windowTo: string;
  commonKeywords: string[];
}

/** 参数步校验：执行窗口、间隔、关键词上限、必填字段与必填参数；通过返回 null。 */
export function validateDrafts(
  drafts: DraftSubtask[],
  collectorMap: Map<string, CollectorOut>,
  input: DraftCheckInput,
): string | null {
  const { mode, intervalMinutes, windowFrom, windowTo, commonKeywords } = input;
  if (!/^\d{2}:\d{2}$/.test(windowFrom) || !/^\d{2}:\d{2}$/.test(windowTo)) {
    return "执行窗口格式应为 HH:mm";
  }
  if (windowTo <= windowFrom) return "执行窗口的结束时间需晚于开始时间";
  if (mode === "continuous" && intervalMinutes < 5) {
    return "持续跟进的最小执行间隔为 5 分钟";
  }
  for (const draft of drafts) {
    const collector = collectorMap.get(draft.collector_code);
    if (!collector) return `采集器 ${draft.collector_code} 当前不可用`;
    const keywords = mergeKeywords(commonKeywords, draft.keywords);
    if (collector.collector_type !== "http_list" && keywords.length === 0) {
      return `「${collector.name}」至少填一个关键词`;
    }
    if (keywords.length > collector.pacing.max_keywords) {
      return `「${collector.name}」最多 ${collector.pacing.max_keywords} 个关键词`;
    }
    if (draft.fields.length === 0) return `「${collector.name}」至少选择一个采集字段`;
    const missingFields = collector.required_fields.filter(
      (field) => !draft.fields.includes(field),
    );
    if (missingFields.length > 0) {
      return `「${collector.name}」缺少必需字段：${missingFields.join("、")}`;
    }
    const missingParams = (collector.params_schema.required ?? []).filter((field) =>
      isEmptyParam(draft.params[field]),
    );
    if (missingParams.length > 0) {
      return `「${collector.name}」必填参数未填：${missingParams.join("、")}`;
    }
  }
  return null;
}

export interface PlanPayloadInput extends DraftCheckInput {
  name: string;
  retryCap: number;
  target: string;
  targetConfig: TargetConfig;
  drafts: DraftSubtask[];
}

/** 组装创建计划载荷：意图（target_kind/target_intent）与每个采集器的子任务一起提交。 */
export function buildPlanPayload(input: PlanPayloadInput): PlanIn {
  const { name, mode, intervalMinutes, retryCap, windowFrom, windowTo } = input;
  return {
    name: name.trim(),
    mode,
    interval_seconds: Math.max(300, Math.round(intervalMinutes * 60)),
    retry_cap: retryCap,
    window_from: windowFrom,
    window_to: windowTo,
    skip_probability: 0,
    remark: "由采集新建向导创建",
    target_kind: input.target === ALL_TARGET ? null : input.target,
    target_intent: { ...input.targetConfig } as Record<string, unknown>,
    subtasks: input.drafts.map((draft) => ({
      collector_code: draft.collector_code,
      keywords: mergeKeywords(input.commonKeywords, draft.keywords),
      params: draft.params,
      fields: draft.fields,
      max_pages_per_keyword: draft.max_pages_per_keyword,
      daily_item_cap: draft.daily_item_cap,
    })),
  };
}
