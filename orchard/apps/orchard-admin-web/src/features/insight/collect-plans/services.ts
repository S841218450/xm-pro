import { del, get, post, put } from "@/lib/request";

import type {
  CollectorOut,
  FileAssetOut,
  FilterStats,
  KeywordProgress,
  PageData,
  PlanDetailOut,
  PlanIn,
  PlanOut,
  RunDetailOut,
  RunOut,
  RunProgress,
  RawDetail,
  RawItem,
  RunStatusItem,
  ParamDraftOut,
  ProbeOut,
  TargetKindOption,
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

/** 业务基调选项（产地价格/农资行情/政策公告/前沿资讯/气象预警/农技知识）。 */
export function listTargetKinds(): Promise<TargetKindOption[]> {
  return get<TargetKindOption[]>(`${BASE}/collectors/target-kinds`);
}

/** 意图换参数草稿：结构化意图 → 参数 + 建议关键词（不落库）。 */
export function buildParamDraft(
  code: string,
  target_intent: Record<string, unknown>,
): Promise<ParamDraftOut> {
  return post<ParamDraftOut>(`${BASE}/collectors/${encodeURIComponent(code)}/param-draft`, {
    target_intent,
  });
}

/** 试采一页：单页限 10 条、不落库；被拒返回 2007/2009 等业务码。 */
export function probeCollector(
  code: string,
  payload: { params?: Record<string, unknown>; keywords?: string[]; fields?: string[] },
): Promise<ProbeOut> {
  return post<ProbeOut>(`${BASE}/collectors/${encodeURIComponent(code)}/probe`, payload);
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

/** C8 轻量进度轮询：带 after_seq 只取新事件（终态再由调用方拉全量）。 */
export function getRunProgress(id: string, afterSeq: number): Promise<RunProgress> {
  return get<RunProgress>(`${BASE}/runs/${id}/progress?after_seq=${afterSeq}`);
}

/** 批量状态轮询：1 次请求拿多行状态（列表只在有进行中任务时调用）。 */
export function listRunStatuses(
  ids: string[],
  signal?: AbortSignal,
): Promise<RunStatusItem[]> {
  if (ids.length === 0) return Promise.resolve([]);
  return get<RunStatusItem[]>(`${BASE}/runs/statuses?ids=${ids.join(",")}`, { signal });
}

/** 关键词进度（按 seq；数量受关键词上限约束，不分页）。 */
export function getRunKeywords(id: string): Promise<KeywordProgress[]> {
  return get<KeywordProgress[]>(`${BASE}/runs/${id}/keywords`);
}

/** 过滤统计：按规则 tag（含版本）聚合。 */
export function getRunFilters(id: string): Promise<FilterStats> {
  return get<FilterStats>(`${BASE}/runs/${id}/filters`);
}

/** 本轮原始行（分页；filtered 只看被规则挡掉的/未被挡的）。 */
export function listRunRaw(
  id: string,
  params: { page?: number; page_size?: number; filtered?: boolean } = {},
): Promise<PageData<RawItem>> {
  return get<PageData<RawItem>>(`${BASE}/runs/${id}/raw${withQuery(params)}`);
}

/** 原始行详情：完整解析 payload。 */
export function getRunRaw(rawId: string): Promise<RawDetail> {
  return get<RawDetail>(`${BASE}/raw/${rawId}`);
}

/** 失败快照文本预览（前 20KB）。 */
export function getFileAsset(assetId: string): Promise<FileAssetOut> {
  return get<FileAssetOut>(`${BASE}/assets/${assetId}`);
}
