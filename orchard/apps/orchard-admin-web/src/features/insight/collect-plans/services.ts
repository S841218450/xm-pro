import { del, get, post, put } from "@/lib/request";

import type {
  CollectorOut,
  PageData,
  PlanDetailOut,
  PlanIn,
  PlanOut,
  RunDetailOut,
  RunOut,
  RunStatusItem,
  TriggerResult,
} from "./types";

const BASE = "/admin/decision";

function withQuery(params: Record<string, string | number | boolean | undefined>): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== "") {
      search.set(key, String(value));
    }
  });
  const qs = search.toString();
  return qs ? `?${qs}` : "";
}

/** 采集器能力清单（已启用），新建/编辑子任务时渲染表单用。 */
export function listCollectors(): Promise<CollectorOut[]> {
  return get<CollectorOut[]>(`${BASE}/collectors`);
}

export function listPlans(params: {
  page?: number;
  page_size?: number;
  keyword?: string;
  enabled?: boolean;
}): Promise<PageData<PlanOut>> {
  return get<PageData<PlanOut>>(`${BASE}/plans${withQuery(params)}`);
}

export function getPlanDetail(id: string): Promise<PlanDetailOut> {
  return get<PlanDetailOut>(`${BASE}/plans/${id}`);
}

export function createPlan(input: PlanIn): Promise<PlanDetailOut> {
  return post<PlanDetailOut>(`${BASE}/plans`, input);
}

export function updatePlan(id: string, input: PlanIn): Promise<PlanDetailOut> {
  return put<PlanDetailOut>(`${BASE}/plans/${id}`, input);
}

/** 停用（后端为软停用，不物理删除）。 */
export function disablePlan(id: string): Promise<null> {
  return del<null>(`${BASE}/plans/${id}`);
}

export function triggerPlan(id: string): Promise<TriggerResult> {
  return post<TriggerResult>(`${BASE}/plans/${id}/trigger`);
}

export function listRuns(params: {
  plan_id?: string;
  status?: string;
  page?: number;
  page_size?: number;
}): Promise<PageData<RunOut>> {
  return get<PageData<RunOut>>(`${BASE}/runs${withQuery(params)}`);
}

export function getRunDetail(id: string): Promise<RunDetailOut> {
  return get<RunDetailOut>(`${BASE}/runs/${id}`);
}

/** 批量状态轮询：1 次请求拿多行状态（列表只在有进行中任务时调用）。 */
export function listRunStatuses(
  ids: string[],
  signal?: AbortSignal,
): Promise<RunStatusItem[]> {
  if (ids.length === 0) return Promise.resolve([]);
  return get<RunStatusItem[]>(`${BASE}/runs/statuses?ids=${ids.join(",")}`, { signal });
}
