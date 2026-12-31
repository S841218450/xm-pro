/** 采集监控：总览统计、开关、运行记录（与后端 decision.schemas 对齐）。 */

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
  enabled: boolean;
  available: boolean;
  last_status: string | null;
  last_run_at: string | null;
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

export interface CollectSwitches {
  enabled: boolean;
  disabled_collectors: string[];
}

export interface MonitorRunStats {
  fetched?: number;
  new?: number;
  filtered?: number;
  persisted?: number;
  terminated_by?: string;
}

/** 列表出参：只含表格列（后端 RunOut）。 */
export interface MonitorRun {
  id: string;
  status: string;
  scope_key?: string | null;
  attempts: number;
  error?: string | null;
  stats?: MonitorRunStats | null;
  created_at: string;
  finished_at?: string | null;
}

export interface RunStatusItem {
  id: string;
  status: string;
  attempts: number;
  finished_at?: string | null;
}

export interface TriggerResult {
  run_ids: string[];
  skipped: string[];
}

export interface PageData<T> {
  list: T[];
  total: number;
  page: number;
  page_size: number;
}
