/** 采集监控视图类型（对应后端 decision.schemas：/admin/decision/monitor/*）。 */

export interface MonitorToday {
  runs: number;
  succeeded: number;
  partial: number;
  failed: number;
  running: number;
}

export interface MonitorWeek {
  runs: number;
  succeeded: number;
  partial: number;
}

export interface MonitorLoginHold {
  collector_code: string;
  failure_kind: string;
}

export interface MonitorCooldown {
  collector_code: string;
  seconds_left: number;
}

export interface MonitorChannel {
  collector_code: string;
  name: string;
  risk_level: string;
  /** 总开关与采集器开关都打开时为 true。 */
  enabled: boolean;
  /** 采集器是否在注册表中启用（代码层面停用的不会调度）。 */
  available: boolean;
  last_status?: string | null;
  last_run_at?: string | null;
}

export interface MonitorOverview {
  enabled: boolean;
  disabled_collectors: string[];
  today: MonitorToday;
  week: MonitorWeek;
  cooldowns: MonitorCooldown[];
  login_holds: MonitorLoginHold[];
  channels: MonitorChannel[];
}

export interface CollectSwitchIn {
  enabled: boolean;
  disabled_collectors: string[];
}

export interface CollectSwitchOut {
  enabled: boolean;
  disabled_collectors: string[];
  updated_at?: string | null;
}

export interface TriggerResult {
  run_ids: string[];
  skipped: string[];
}

/** 用户过滤规则（collect_filter_rule）：words 存 params.words，修改即升版本。 */
export interface FilterRuleOut {
  id: string;
  name: string;
  rule_code: "keyword_exclude" | "keyword_include" | string;
  words: string[];
  enabled: boolean;
  version: number;
  updated_at: string;
}

export interface FilterRuleIn {
  name: string;
  rule_code: "keyword_exclude" | "keyword_include";
  words: string[];
  enabled?: boolean;
}

export interface RuleTestOut {
  filtered: boolean;
  tag: string | null;
  message: string | null;
  hits: { tag: string; message: string }[];
}

/** 清洗漏斗（近 N 日 run 统计聚合）。 */
export interface FunnelLayerOut {
  key: string;
  label: string;
  count: number;
  drop_filtered: number;
  drop_duplicated: number;
}

export interface FunnelOut {
  window_days: number;
  runs: number;
  layers: FunnelLayerOut[];
}

/** 工作台告警项（冷却 / 熔断 / 空结果 / 失败轮次）。 */
export interface WorkbenchAlertOut {
  level: "alert" | "warn" | "info" | string;
  kind: string;
  collector_code?: string | null;
  title: string;
  message: string;
  run_id?: string | null;
  occurred_at?: string | null;
}
