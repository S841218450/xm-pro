import { del, get, post, put } from "@/lib/request";

import type {
  CollectSwitchIn,
  CollectSwitchOut,
  FilterRuleIn,
  FilterRuleOut,
  FunnelOut,
  MonitorOverview,
  RuleTestOut,
  TriggerResult,
  WorkbenchAlertOut,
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

/** 人工确认已重新登录后解除「登录待处理」（幂等）；解除后由调度恢复入队。 */
export function releaseLoginHold(
  collectorCode: string,
): Promise<{ collector_code: string; released: boolean }> {
  return post<{ collector_code: string; released: boolean }>(
    `${BASE}/collectors/${encodeURIComponent(collectorCode)}/login-hold/release`,
  );
}

/** 手动触发某采集器一轮（不绕冷却；采集关闭时后端返回 2009）。 */
export function triggerCollector(collectorCode: string): Promise<TriggerResult> {
  return post<TriggerResult>(`${BASE}/monitor/trigger/${encodeURIComponent(collectorCode)}`);
}

/** 清洗漏斗（近 N 日聚合，服务端按 run 统计汇总）。 */
export function getWorkbenchFunnel(days: number): Promise<FunnelOut> {
  return get<FunnelOut>(`${BASE}/workbench/funnel?days=${days}`);
}

/** 工作台告警列表：当前冷却 + 近 24h 熔断/空结果/被拒事件 + 失败轮次。 */
export function getWorkbenchAlerts(): Promise<{ items: WorkbenchAlertOut[] }> {
  return get<{ items: WorkbenchAlertOut[] }>(`${BASE}/workbench/alerts`);
}

/** 过滤规则列表（分页）。 */
export function listRules(
  params: { page?: number; page_size?: number; keyword?: string } = {},
): Promise<{ list: FilterRuleOut[]; total: number; page: number; page_size: number }> {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== "") search.set(key, String(value));
  });
  const qs = search.toString();
  return get(`${BASE}/rules${qs ? `?${qs}` : ""}`);
}

export function createRule(input: FilterRuleIn): Promise<FilterRuleOut> {
  return post<FilterRuleOut>(`${BASE}/rules`, input);
}

export function updateRule(
  id: string,
  input: { name?: string; words?: string[]; enabled?: boolean },
): Promise<FilterRuleOut> {
  return put<FilterRuleOut>(`${BASE}/rules/${id}`, input);
}

/** 停用（不物理删除：历史 filtered_by 标签仍指向该规则版本）。 */
export function disableRule(id: string): Promise<null> {
  return del<null>(`${BASE}/rules/${id}`);
}

/** 试匹配：粘贴标题/摘要即时判定（内置规则 + 启用中的用户规则），不落库。 */
export function testRuleMatch(input: { title: string; summary?: string }): Promise<RuleTestOut> {
  return post<RuleTestOut>(`${BASE}/rules/test-match`, input);
}
