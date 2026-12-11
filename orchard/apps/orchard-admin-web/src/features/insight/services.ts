import { get, post } from "@/lib/request";

import type { PriceManualIn, PriceSeries, PriceSnapshot, PriceVariety } from "./types";

const BASE = "/admin/decision/prices";

export interface PriceQuery {
  variety?: string;
  region?: string;
  days?: number;
}

function withQuery(params: PriceQuery): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== "") search.set(key, String(value));
  });
  const qs = search.toString();
  return qs ? `?${qs}` : "";
}

/** 有价格数据的品种（供选择器与涨跌榜）。 */
export function listPriceVarieties(params: PriceQuery = {}): Promise<PriceVariety[]> {
  return get<PriceVariety[]>(`${BASE}/varieties${withQuery(params)}`);
}

/** 某品种的价格时序（未传品种时后端取最近有数据的一个）。 */
export function getPriceSeries(params: PriceQuery = {}): Promise<PriceSeries> {
  return get<PriceSeries>(`${BASE}/series${withQuery(params)}`);
}

/** 人工录入一条产地行情（采集关闭时的回退路径，source=manual）。 */
export function createManualPrice(payload: PriceManualIn): Promise<PriceSnapshot> {
  return post<PriceSnapshot>(`${BASE}`, payload);
}
