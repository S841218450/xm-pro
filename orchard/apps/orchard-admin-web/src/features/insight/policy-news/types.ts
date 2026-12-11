/** 政策/资讯：后端 collect_base_item 投影（分类/已读/来源链接，不含原文）。 */

export type InfoType = "policy" | "news" | "alarm";

export interface InfoItem {
  id: string;
  info_type: string;
  title: string;
  summary: string | null;
  source_url: string;
  author: string | null;
  published_at: string | null;
  is_read: boolean;
  first_seen_at: string;
}

export interface InfoPage {
  list: InfoItem[];
  total: number;
  page: number;
  page_size: number;
}
