/** 政策/资讯：后端 collect_base_item 投影（分类/已读/来源链接，不含原文）。 */

export type InfoType = "policy" | "news" | "alarm" | "knowledge";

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
  /** ASR 二期转写状态：not_applicable/pending/running/success/failed/stalled */
  transcript_state?: string;
  transcript_source?: string | null;
  transcript_model?: string | null;
  transcript_text?: string | null;
  transcript_at?: string | null;
}

export interface InfoPage {
  list: InfoItem[];
  total: number;
  page: number;
  page_size: number;
}

/** 人工录入政策/资讯：类型 + 标题 + 来源链接（摘要可选，不存原文）。 */
export interface InfoIn {
  info_type: InfoType;
  title: string;
  summary?: string;
  source_url?: string;
  author?: string;
  published_at?: string;
}
