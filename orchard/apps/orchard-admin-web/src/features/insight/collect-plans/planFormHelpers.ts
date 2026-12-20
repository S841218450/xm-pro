import type {
  CollectorOut,
  CollectorParams,
  JsonSchemaProperty,
  ParamValue,
  PlanDetailOut,
  PlanMode,
} from "./types";

/** 前端子任务草稿：编辑期只存表单值，提交时才拼成 SubTaskIn。 */
export interface SubTaskDraft {
  key: string;
  collector_code: string;
  keywords: string[];
  params: CollectorParams;
  fields: string[];
  max_pages_per_keyword: number;
}

export interface PlanBaseValues {
  name: string;
  mode: PlanMode;
  interval_minutes: number;
  retry_cap: number;
  window_from: string;
  window_to: string;
  skip_probability: number;
  remark: string;
}

export const MODE_OPTIONS: { label: string; value: PlanMode }[] = [
  { label: "持续跟进", value: "continuous" },
  { label: "周期补全", value: "backfill" },
];

export const RISK_COLOR: Record<string, string> = {
  low: "green",
  medium: "orange",
  high: "red",
};

let draftSeq = 0;

export function nextDraftKey(): string {
  draftSeq += 1;
  return `subtask-${draftSeq}`;
}

function isPlanMode(value: string): value is PlanMode {
  return value === "continuous" || value === "backfill";
}

/** 按 JSON Schema 的 type 把一个任意值收敛成控件可用的参数值。 */
function coerceParam(prop: JsonSchemaProperty, raw: unknown): ParamValue {
  if (prop.type === "array") {
    return Array.isArray(raw) ? raw.filter((item): item is string => typeof item === "string") : [];
  }
  if (prop.type === "integer" || prop.type === "number") {
    if (typeof raw === "number") return raw;
    const parsed = Number(raw);
    return Number.isFinite(parsed) ? parsed : (prop.minimum ?? 0);
  }
  if (typeof raw === "string") return raw;
  if (raw === undefined || raw === null) return "";
  return String(raw);
}

/** 采集器默认参数：优先 default_params，其次 schema 里的 default。 */
export function defaultParamsOf(collector: CollectorOut): CollectorParams {
  const properties = collector.params_schema.properties ?? {};
  const params: CollectorParams = {};
  Object.entries(properties).forEach(([name, prop]) => {
    const fallback = name in collector.default_params ? collector.default_params[name] : prop.default;
    params[name] = coerceParam(prop, fallback);
  });
  return params;
}

/** 回填已有子任务参数（按当前能力清单的 schema 校正类型）。 */
function paramsOfCollector(
  collector: CollectorOut | undefined,
  raw: Record<string, unknown>,
): CollectorParams {
  if (!collector) {
    const params: CollectorParams = {};
    Object.entries(raw).forEach(([name, value]) => {
      if (typeof value === "string" || typeof value === "number") {
        params[name] = value;
      } else if (Array.isArray(value)) {
        params[name] = value.filter((item): item is string => typeof item === "string");
      }
    });
    return params;
  }
  const properties = collector.params_schema.properties ?? {};
  const params: CollectorParams = {};
  Object.entries(properties).forEach(([name, prop]) => {
    const value = name in raw ? raw[name] : prop.default;
    params[name] = coerceParam(prop, value);
  });
  return params;
}

export function draftsFromPlan(plan: PlanDetailOut | null, collectors: CollectorOut[]): SubTaskDraft[] {
  if (!plan) return [];
  const byCode = new Map(collectors.map((collector) => [collector.code, collector]));
  return plan.subtasks.map((subtask) => {
    const collector = byCode.get(subtask.collector_code);
    return {
      key: nextDraftKey(),
      collector_code: subtask.collector_code,
      keywords: subtask.keywords,
      params: paramsOfCollector(collector, subtask.params),
      fields: subtask.fields,
      max_pages_per_keyword: subtask.max_pages_per_keyword || 10,
    };
  });
}

export function baseValuesOf(plan: PlanDetailOut | null): PlanBaseValues {
  if (!plan) {
    return {
      name: "",
      mode: "continuous",
      interval_minutes: 1440,
      retry_cap: 3,
      window_from: "04:00",
      window_to: "07:00",
      skip_probability: 0,
      remark: "",
    };
  }
  return {
    name: plan.name,
    mode: isPlanMode(plan.mode) ? plan.mode : "continuous",
    interval_minutes: Math.max(5, Math.round(plan.interval_seconds / 60)),
    retry_cap: plan.retry_cap,
    window_from: plan.window_from,
    window_to: plan.window_to,
    skip_probability: plan.skip_probability,
    remark: plan.remark ?? "",
  };
}

/** 风险档与礼貌参数，只读展示（用户只能更保守，不能更激进）。 */
export function pacingText(collector: CollectorOut): string {
  const pacing = collector.pacing;
  const runs = pacing.daily_runs > 0 ? `每日 ${pacing.daily_runs} 次` : "每日不限次";
  const items = pacing.daily_items > 0 ? `每日 ${pacing.daily_items} 条` : "每日不限量";
  return [
    collector.risk_level,
    `关键词间隔 ${pacing.key_pause_min_seconds}–${pacing.key_pause_max_seconds}s`,
    `页面间隔 ${pacing.page_pause_min_seconds}–${pacing.page_pause_max_seconds}s`,
    runs,
    items,
    `最多 ${pacing.max_keywords} 个关键词`,
  ].join(" · ");
}

export function isEmptyParam(value: ParamValue | undefined): boolean {
  if (value === undefined) return true;
  if (Array.isArray(value)) return value.length === 0;
  if (typeof value === "string") return value.trim() === "";
  return false;
}
