/** 生产域接口层：/admin/production 计划 / 任务 / 巡园 / 用药施肥记录。 */

import { del, get, post, put } from "@/lib/request";

import type { PageData } from "./types";
import type {
  ScoutingInput,
  ScoutingItem,
  WorkPlanInput,
  WorkPlanItem,
  WorkRecordInput,
  WorkRecordItem,
  WorkTaskInput,
  WorkTaskItem,
} from "./types";

const BASE = "/admin/production";

function withQuery(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== "") {
      search.set(key, String(value));
    }
  });
  const qs = search.toString();
  return qs ? `?${qs}` : "";
}

// ---- 生产计划 ----

export function listPlans(params: {
  page?: number;
  page_size?: number;
  keyword?: string;
}): Promise<PageData<WorkPlanItem>> {
  return get<PageData<WorkPlanItem>>(`${BASE}/plans${withQuery(params)}`);
}

export function createPlan(input: WorkPlanInput): Promise<WorkPlanItem> {
  return post<WorkPlanItem>(`${BASE}/plans`, input);
}

export function updatePlan(id: string, input: Partial<WorkPlanInput>): Promise<WorkPlanItem> {
  return put<WorkPlanItem>(`${BASE}/plans/${id}`, input);
}

export function deletePlan(id: string): Promise<null> {
  return del<null>(`${BASE}/plans/${id}`);
}

// ---- 农事任务 ----

export function listTasks(params: {
  page?: number;
  page_size?: number;
  keyword?: string;
  status?: string;
  type?: string;
}): Promise<PageData<WorkTaskItem>> {
  return get<PageData<WorkTaskItem>>(`${BASE}/tasks${withQuery(params)}`);
}

export function createTask(input: WorkTaskInput): Promise<WorkTaskItem> {
  return post<WorkTaskItem>(`${BASE}/tasks`, input);
}

export function updateTask(id: string, input: Partial<WorkTaskInput>): Promise<WorkTaskItem> {
  return put<WorkTaskItem>(`${BASE}/tasks/${id}`, input);
}

export function deleteTask(id: string): Promise<null> {
  return del<null>(`${BASE}/tasks/${id}`);
}

// ---- 巡园记录 ----

export function listScoutings(params: {
  page?: number;
  page_size?: number;
  keyword?: string;
}): Promise<PageData<ScoutingItem>> {
  return get<PageData<ScoutingItem>>(`${BASE}/scouting-records${withQuery(params)}`);
}

export function createScouting(input: ScoutingInput): Promise<ScoutingItem> {
  return post<ScoutingItem>(`${BASE}/scouting-records`, input);
}

export function updateScouting(id: string, input: Partial<ScoutingInput>): Promise<ScoutingItem> {
  return put<ScoutingItem>(`${BASE}/scouting-records/${id}`, input);
}

export function deleteScouting(id: string): Promise<null> {
  return del<null>(`${BASE}/scouting-records/${id}`);
}

// ---- 用药/施肥记录 ----

export function listWorkRecords(params: {
  page?: number;
  page_size?: number;
  keyword?: string;
}): Promise<PageData<WorkRecordItem>> {
  return get<PageData<WorkRecordItem>>(`${BASE}/work-records${withQuery(params)}`);
}

export function createWorkRecord(input: WorkRecordInput): Promise<WorkRecordItem> {
  return post<WorkRecordItem>(`${BASE}/work-records`, input);
}

export function updateWorkRecord(
  id: string,
  input: Partial<WorkRecordInput>,
): Promise<WorkRecordItem> {
  return put<WorkRecordItem>(`${BASE}/work-records/${id}`, input);
}

export function deleteWorkRecord(id: string): Promise<null> {
  return del<null>(`${BASE}/work-records/${id}`);
}
