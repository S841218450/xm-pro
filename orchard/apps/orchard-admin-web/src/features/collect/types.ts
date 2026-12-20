/** 采集监控视图类型（对应后端 decision.schemas：/admin/decision/monitor/*）。 */

export interface MonitorToday {
  runs: number;
  succeeded: number;
  failed: number;
  running: number;
}

export interface MonitorWeek {
  runs: number;
  succeeded: number;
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
