/** 市场洞察：价格时序与品种排行的前端类型（与后端 decision.schemas 对齐）。 */

export interface PricePoint {
  sample_at: string;
  price: string;
  unit: string;
}

export interface PriceSummary {
  count: number;
  first_price: string | null;
  latest_price: string | null;
  min_price: string | null;
  max_price: string | null;
  change_pct: number | null;
}

export interface PriceSeries {
  variety: string;
  region: string | null;
  unit: string | null;
  points: PricePoint[];
  summary: PriceSummary;
}

export interface PriceVariety {
  variety: string;
  /** 价格分类：produce 产地价 / fertilizer 化肥 / pesticide 农药 / index 指数 */
  category?: string;
  regions: string[];
  samples: number;
  latest_price: string;
  latest_at: string;
  unit: string;
}

/** 人工录入行情：价格按字符串传，避免毫厘级精度在 JSON number 里丢失。 */
export interface PriceManualIn {
  variety: string;
  region: string;
  price: string;
  unit: string;
  sample_at: string;
  source_url?: string;
}

export interface PriceSnapshot {
  id: string;
  source: string;
  region: string;
  variety: string;
  price: string;
  unit: string;
  sample_at: string;
}
