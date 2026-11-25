export type ConfigType = "text" | "number" | "bool" | "secret";

export interface ConfigItem {
  id: number;
  namespace: string;
  key: string;
  value: string;
  type: ConfigType;
  remark: string;
}

export interface AuditLogItem {
  id: number;
  time: string;
  user: string;
  action: string;
  target: string;
  ip: string;
  result: "success" | "fail";
}

export interface LoginLogItem {
  id: number;
  time: string;
  user: string;
  ip: string;
  ua: string;
  result: "success" | "fail";
}

export interface RunLogLine {
  id: number;
  time: string;
  level: "INFO" | "WARN" | "ERROR";
  text: string;
}

export interface TaskItem {
  id: number;
  name: string;
  tool: string;
  cron: string;
  enabled: boolean;
  lastRun: string;
  nextRun: string;
}

export interface TaskHistoryItem {
  id: number;
  taskId: number;
  time: string;
  duration: string;
  result: "success" | "fail";
  detail: string;
}
