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

// ---- 员工 ----

export type EmployeeStatus = "active" | "inactive";

export const EMPLOYEE_STATUS_LABEL: Record<EmployeeStatus, string> = {
  active: "在职",
  inactive: "停用",
};

export interface Employee {
  id: string;
  name: string;
  phone: string | null;
  role: string | null;
  status: EmployeeStatus;
  created_at: string;
  updated_at: string;
}

export interface EmployeeInput {
  name: string;
  phone?: string;
  role?: string;
  status?: EmployeeStatus;
}

// ---- 客户 ----

export type CustomerType = "wholesale" | "group" | "individual";
export type CustomerLevel = "A" | "B" | "C";

export const CUSTOMER_TYPE_LABEL: Record<CustomerType, string> = {
  wholesale: "批发",
  group: "团购",
  individual: "个人",
};

export const CUSTOMER_LEVEL_LABEL: Record<CustomerLevel, string> = {
  A: "重点",
  B: "常规",
  C: "零散",
};

export interface Customer {
  id: string;
  name: string;
  phone: string | null;
  type: CustomerType;
  level: CustomerLevel | null;
  created_at: string;
  updated_at: string;
}

export interface CustomerInput {
  name: string;
  phone?: string;
  type?: CustomerType;
  level?: CustomerLevel;
}