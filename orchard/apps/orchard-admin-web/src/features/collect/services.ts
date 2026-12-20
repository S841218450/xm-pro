import { get, post, put } from "@/lib/request";

import type {
  CollectSwitchIn,
  CollectSwitchOut,
  MonitorOverview,
  TriggerResult,
} from "./types";

const BASE = "/admin/decision";

/** 采集监控总览：总开关、今日/近 7 日统计、冷却、各采集器最近状态。 */
export function getMonitorOverview(): Promise<MonitorOverview> {
  return get<MonitorOverview>(`${BASE}/monitor/overview`);
}

/** 保存总开关与采集器级开关（停用列表只接受已注册的采集器）。 */
export function updateCollectSwitches(input: CollectSwitchIn): Promise<CollectSwitchOut> {
  return put<CollectSwitchOut>(`${BASE}/monitor/switches`, input);
}

/** 手动触发某采集器一轮（不绕冷却；采集关闭时后端返回 2009）。 */
export function triggerCollector(collectorCode: string): Promise<TriggerResult> {
  return post<TriggerResult>(`${BASE}/monitor/trigger/${encodeURIComponent(collectorCode)}`);
}
