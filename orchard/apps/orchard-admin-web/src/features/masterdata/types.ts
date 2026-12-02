/** 主数据视图类型（对应后端 masterdata.schemas；Decimal 序列化为字符串）。 */

export interface PageData<T> {
  list: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface Farm {
  id: string;
  name: string;
  area_mu: string | null;
  address: string | null;
  contact: string | null;
  created_at: string;
  updated_at: string;
}

export interface FarmInput {
  name: string;
  area_mu?: string;
  address?: string;
  contact?: string;
}

export interface Plot {
  id: string;
  farm_id: string;
  name: string;
  area_mu: string | null;
  boundary_geojson: Record<string, unknown> | null;
  soil_type: string | null;
  created_at: string;
  updated_at: string;
}

export interface PlotInput {
  farm_id: string;
  name: string;
  area_mu?: string;
  soil_type?: string;
}

export interface Variety {
  id: string;
  name: string;
  category: string | null;
  maturity_days: number | null;
  remark: string | null;
  created_at: string;
  updated_at: string;
}

export interface VarietyInput {
  name: string;
  category?: string;
  maturity_days?: number;
  remark?: string;
}