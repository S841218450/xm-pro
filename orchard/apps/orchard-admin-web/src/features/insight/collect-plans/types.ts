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

export interface PlanOut {
  id: string;
  name: string;
  mode: string;
  enabled: boolean;
  interval_seconds: number;
  retry_cap: number;
  window_from: string;
  window_to: string;
  skip_probability: number;
  remark?: string | null;
  subtask_count: number;
  created_at: string;
  updated_at: string;
}

export interface PlanDetailOut extends PlanOut {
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

export interface RunOut {
  id: string;
  type: string;
  status: string;
  scope_key?: string | null;
  attempts: number;
  subtask_id?: string | null;
  started_at?: string | null;
  finished_at?: string | null;
  error?: string | null;
  stats?: RunStats | null;
  created_at: string;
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
  events: RunEvent[];
}

export interface TriggerResult {
  run_ids: string[];
  skipped: string[];
}
