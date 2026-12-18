/** 生产域契约类型（对齐 orchard/apps/api production 简化口径，2026-12-17 决策）。
 *
 * 字段为后端 snake_case 原样：只存英文短码/UTC 时间。计划无状态与品种；
 * 任务类型无 patrol（归入 other）；执行记录 = 用药/施肥记录，按 kind 区分。
 */

import type { PageData } from "@orchard/shared/types";

export type { PageData };

export type TaskType = "prune" | "fertilize" | "irrigate" | "spray" | "bag" | "harvest" | "other";
export type TaskStatus = "planned" | "assigned" | "doing" | "done" | "canceled";
export type ScoutingSeverity = "low" | "medium" | "high";
export type WorkRecordKind = "pesticide" | "fertilizer";

export const TASK_TYPE_LABEL: Record<TaskType, string> = {
  prune: "修剪",
  fertilize: "施肥",
  irrigate: "灌溉",
  spray: "打药",
  bag: "套袋",
  harvest: "采摘",
  other: "其他",
};

export const TASK_TYPE_OPTIONS = (Object.keys(TASK_TYPE_LABEL) as TaskType[]).map((value) => ({
  label: TASK_TYPE_LABEL[value],
  value,
}));

export const TASK_STATUS_LABEL: Record<TaskStatus, string> = {
  planned: "待开始",
  assigned: "已派工",
  doing: "执行中",
  done: "已完成",
  canceled: "已取消",
};

export const SCOUTING_SEVERITY_LABEL: Record<ScoutingSeverity, string> = {
  low: "轻微",
  medium: "关注",
  high: "严重",
};

export const SCOUTING_SEVERITY_OPTIONS = (
  Object.keys(SCOUTING_SEVERITY_LABEL) as ScoutingSeverity[]
).map((value) => ({ label: SCOUTING_SEVERITY_LABEL[value], value }));

export const WORK_RECORD_KIND_LABEL: Record<WorkRecordKind, string> = {
  pesticide: "用药",
  fertilizer: "施肥",
};

export const WORK_RECORD_KIND_OPTIONS = (Object.keys(WORK_RECORD_KIND_LABEL) as WorkRecordKind[]).map(
  (value) => ({ label: WORK_RECORD_KIND_LABEL[value], value }),
);

/* ---------- 列表条目（后端列表出参只带表格列） ---------- */

export interface WorkPlanItem {
  id: string;
  plot_id: string;
  season: string;
  title: string;
  start_at: string;
  end_at: string;
  updated_at: string;
  remark: string | null;
}

export interface WorkTaskItem {
  id: string;
  plan_id: string | null;
  plot_id: string;
  type: TaskType;
  title: string;
  assignee_id: string | null;
  planned_at: string;
  status: TaskStatus;
  updated_at: string;
  remark: string | null;
}

export interface ScoutingItem {
  id: string;
  plot_id: string;
  found_at: string;
  issue_type: string;
  severity: ScoutingSeverity;
  updated_at: string;
  note: string | null;
}

export interface WorkRecordItem {
  id: string;
  plot_id: string;
  kind: WorkRecordKind;
  material_name: string;
  quantity: number;
  unit: string;
  operated_at: string;
  updated_at: string;
  note: string | null;
}

/* ---------- 写入参数 ---------- */

export interface WorkPlanInput {
  plot_id: string;
  season: string;
  title: string;
  start_at: string;
  end_at: string;
  remark?: string;
}

export interface WorkTaskInput {
  plan_id?: string;
  plot_id: string;
  type: TaskType;
  title: string;
  assignee_id?: string;
  planned_at: string;
  status?: TaskStatus;
  remark?: string;
}

export interface ScoutingInput {
  plot_id: string;
  found_at: string;
  issue_type: string;
  severity: ScoutingSeverity;
  note?: string;
}

export interface WorkRecordInput {
  plot_id: string;
  kind: WorkRecordKind;
  material_name: string;
  quantity: number;
  unit: string;
  operator_employee_id?: string;
  operated_at: string;
  note?: string;
}

/* ---------- 下拉引用数据 ---------- */

export interface PlotRefItem {
  id: string;
  name: string;
}

export interface EmployeeRefItem {
  id: string;
  name: string;
  status: string;
}
