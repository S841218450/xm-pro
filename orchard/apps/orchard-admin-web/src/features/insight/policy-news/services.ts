import { get, post } from "@/lib/request";

import type { InfoIn, InfoItem, InfoPage, InfoType } from "./types";

const BASE = "/admin/decision/infos";

export interface InfoQuery {
  info_type?: InfoType;
  keyword?: string;
  unread_only?: boolean;
  page?: number;
  page_size?: number;
  days?: number;
}

function withQuery(params: InfoQuery): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value === undefined || value === "" || value === false) return;
    search.set(key, String(value));
  });
  const qs = search.toString();
  return qs ? `?${qs}` : "";
}

/** 政策/资讯列表（分页；默认只看近 90 天）。 */
export function listInfos(params: InfoQuery = {}): Promise<InfoPage> {
  return get<InfoPage>(`${BASE}${withQuery(params)}`);
}

/** 标记已读/未读（写操作，请求层自动带幂等键）。 */
export function setInfoRead(infoId: string, read = true): Promise<InfoItem> {
  return post<InfoItem>(`${BASE}/${encodeURIComponent(infoId)}/read?read=${read}`);
}

/** 人工录入政策/资讯（按链接或标题+日期去重，不存原文）。 */
export function createInfo(payload: InfoIn): Promise<InfoItem> {
  return post<InfoItem>(`${BASE}`, payload);
}
