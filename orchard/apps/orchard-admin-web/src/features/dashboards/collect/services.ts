import { get, post, put } from "@/lib/request";

import type {
  CollectSwitches,
  MonitorOverview,
  MonitorRun,
  PageData,
  RunStatusItem,
  TriggerResult,
} from "./types";

const BASE = "/admin/decision";

/** 监控总览：开关、今日/近 7 日统计、冷却、各采集器最后状态。 */
export function getMonitorOverview(): Promise<MonitorOverview> {
  return get<MonitorOverview>(`${BASE}/monitor/overview`);
}

/** 保存总开关与采集器级开关（服务端持久化，调度/worker 立即生效）。 */
export function updateSwitches(payload: CollectSwitches): Promise<CollectSwitches> {
  return put<CollectSwitches>(`${BASE}/monitor/switches`, payload);
}

/** 手动触发某采集器一轮（不绕冷却；采集关闭时后端返回 2009）。 */
export function triggerCollector(collectorCode: string): Promise<TriggerResult> {
  return post<TriggerResult>(`${BASE}/monitor/trigger/${encodeURIComponent(collectorCode)}`);
}

export function listMonitorRuns(params: {
  page?: number;
  page_size?: number;
  status?: string;
}): Promise<PageData<MonitorRun>> {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== "") search.set(key, String(value));
  });
  const qs = search.toString();
  return get<PageData<MonitorRun>>(`${BASE}/runs${qs ? `?${qs}` : ""}`);
}

/** 批量状态轮询：一次拿多行状态（最多 100）。 */
export function listRunStatuses(
  ids: string[],
  signal?: AbortSignal,
): Promise<RunStatusItem[]> {
  const search = new URLSearchParams({ ids: ids.join(",") });
  return get<RunStatusItem[]>(`${BASE}/runs/statuses?${search.toString()}`, { signal });
}
