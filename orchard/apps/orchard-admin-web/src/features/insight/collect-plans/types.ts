/** 采集计划视图类型（对应后端 decision.schemas：/admin/decision/*）。 */

export interface PageData<T> {
  list: T[];
  total: number;
  page: number;
  page_size: number;
}

/** 计划模式：持续跟进 / 周期补全。 */
export type PlanMode = "continuous" | "backfill";

/** 采集参数取值：数组参数用 string[]，数字参数用 number，其余用 string。 */
export type ParamValue = string | number | string[];

/** 子任务参数集合（key 取 params_schema.properties 的属性名）。 */
export type CollectorParams = Record<string, ParamValue>;

export interface Pacing {
  key_pause_min_seconds: number;
  key_pause_max_seconds: number;
  page_pause_min_seconds: number;
  page_pause_max_seconds: number;
  daily_runs: number;
  daily_items: number;
  cooldown_minutes: number;
  max_concurrency: number;
  max_keywords: number;
}

/** params_schema.properties 的单项（JSON Schema 子集，前端按 type 渲染控件）。 */
export interface JsonSchemaProperty {
  type?: string;
  title?: string;
  description?: string;
  default?: unknown;
  minimum?: number;
  maximum?: number;
  minItems?: number;
  maxItems?: number;
  items?: { type?: string };
}

export interface ParamsSchema {
  type?: string;
  properties?: Record<string, JsonSchemaProperty>;
  required?: string[];
}

/** 采集器能力下发：前端据此渲染子任务表单。 */
export interface CollectorOut {
  code: string;
  name: string;
  collector_type: string;
  risk_level: string;
  pagination_kind: string;
  dedupe_kind: string;
  available_fields: string[];
  required_fields: string[];
  default_params: Record<string, unknown>;
  params_schema: ParamsSchema;
  pacing: Pacing;
  enabled: boolean;
  notes: string;
}

export interface SubTaskIn {
  collector_code: string;
  keywords: string[];
  params: CollectorParams;
  fields: string[];
  risk_override?: Record<string, number>;
  daily_item_cap?: number;
  max_pages_per_keyword?: number;
}

export interface SubTaskOut {
  id: string;
  collector_code: string;
  collector_name: string;
  collector_type: string;
  risk_level: string;
  enabled: boolean;
  keywords: string[];
  params: Record<string, unknown>;
  fields: string[];
  page_size: number;
  max_pages_per_keyword: number;
  daily_item_cap: number;
  watermark_from?: string | null;
  watermark_to?: string | null;
}

export interface PlanIn {
  name: string;
  mode: PlanMode;
  interval_seconds: number;
  retry_cap: number;
  window_from: string;
  window_to: string;
  skip_probability: number;
  remark?: string;
  subtasks: SubTaskIn[];
}

/** 列表出参：只含表格列（后端已按规范裁剪，明细字段见 PlanDetailOut）。 */
export interface PlanOut {
  id: string;
  name: string;
  mode: string;
  enabled: boolean;
  window_from: string;
  window_to: string;
  subtask_count: number;
  updated_at: string;
}

export interface PlanDetailOut extends PlanOut {
  interval_seconds: number;
  retry_cap: number;
  skip_probability: number;
  remark?: string | null;
  created_at: string;
  subtasks: SubTaskOut[];
}

/** 执行统计：抓取 / 新增 / 过滤 / 落库 + 终止原因。 */
export interface RunStats {
  fetched?: number;
  new?: number;
  filtered?: number;
  persisted?: number;
  terminated_by?: string;
}

/** 列表出参：不含 stats/type 等明细（明细见 RunDetailOut）。 */
export interface RunOut {
  id: string;
  status: string;
  scope_key?: string | null;
  attempts: number;
  error?: string | null;
  /** 列表里就有「抓取/新增/落库」摘要列，所以 stats 属于被消费字段 */
  stats?: RunStats | null;
  finished_at?: string | null;
  created_at: string;
}

/** 状态轮询出参：只给变化字段。 */
export interface RunStatusOut {
  status: string;
  attempts: number;
  finished_at?: string | null;
}

/** 批量轮询项：多一个 id，用于按行合并。 */
export interface RunStatusItem extends RunStatusOut {
  id: string;
}

export interface RunEvent {
  seq: number;
  stage: string;
  level: string;
  message: string;
  payload?: Record<string, unknown> | null;
  created_at: string;
}

export interface RunDetailOut extends RunOut {
  type: string;
  subtask_id?: string | null;
  started_at?: string | null;
  events: RunEvent[];
}

export interface TriggerResult {
  run_ids: string[];
  skipped: string[];
}

/** 关键词进度：搜索型一行一个关键词；列表型只有伪关键词 `*`。 */
export interface KeywordProgress {
  id: string;
  keyword: string;
  seq: number;
  status: string;
  attempts: number;
  page_cursor: number;
  fetched_count: number;
}

/** 原始行列表项：不含 payload（明细走 RawDetail）。 */
export interface RawItem {
  id: string;
  title: string | null;
  source_url: string;
  fingerprint: string;
  filtered_by: string | null;
  fetched_at: string;
}

export interface RawDetail extends RawItem {
  run_id: string;
  keyword_id: string | null;
  subtask_id: string;
  fingerprint_algo: string;
  payload: Record<string, unknown>;
}

export interface FilterRuleCount {
  tag: string;
  count: number;
}

export interface FilterStats {
  total: number;
  filtered: number;
  passed: number;
  by_rule: FilterRuleCount[];
}

/** 失败快照：只回文本预览，不含文件路径。 */
export interface FileAssetOut {
  id: string;
  kind: string;
  content_type: string;
  size_bytes: number;
  created_at: string;
  preview: string | null;
}
