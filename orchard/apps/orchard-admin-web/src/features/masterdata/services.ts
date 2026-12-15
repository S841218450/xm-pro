import { del, get, post, put } from "@/lib/request";

import type {
  Customer,
  CustomerInput,
  CustomerType,
  Employee,
  EmployeeInput,
  EmployeeStatus,
  Farm,
  FarmInput,
  PageData,
  Plot,
  PlotInput,
  Variety,
  VarietyInput,
} from "./types";

const BASE = "/admin/masterdata";

function withQuery(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== "") {
      search.set(key, String(value));
    }
  });
  const qs = search.toString();
  return qs ? `?${qs}` : "";
}

// ---- 果园 ----

export function listFarms(params: {
  page?: number;
  page_size?: number;
  keyword?: string;
}): Promise<PageData<Farm>> {
  return get<PageData<Farm>>(`${BASE}/farms${withQuery(params)}`);
}

export function createFarm(input: FarmInput): Promise<Farm> {
  return post<Farm>(`${BASE}/farms`, input);
}

export function updateFarm(id: string, input: Partial<FarmInput>): Promise<Farm> {
  return put<Farm>(`${BASE}/farms/${id}`, input);
}

export function deleteFarm(id: string): Promise<null> {
  return del<null>(`${BASE}/farms/${id}`);
}

// ---- 地块 ----

export function listPlots(params: {
  page?: number;
  page_size?: number;
  keyword?: string;
  farm_id?: string;
}): Promise<PageData<Plot>> {
  return get<PageData<Plot>>(`${BASE}/plots${withQuery(params)}`);
}

export function createPlot(input: PlotInput): Promise<Plot> {
  return post<Plot>(`${BASE}/plots`, input);
}

export function updatePlot(id: string, input: Partial<PlotInput>): Promise<Plot> {
  return put<Plot>(`${BASE}/plots/${id}`, input);
}

export function deletePlot(id: string): Promise<null> {
  return del<null>(`${BASE}/plots/${id}`);
}

// ---- 品种 ----

export function listVarieties(params: {
  page?: number;
  page_size?: number;
  keyword?: string;
}): Promise<PageData<Variety>> {
  return get<PageData<Variety>>(`${BASE}/varieties${withQuery(params)}`);
}

export function createVariety(input: VarietyInput): Promise<Variety> {
  return post<Variety>(`${BASE}/varieties`, input);
}

export function updateVariety(id: string, input: Partial<VarietyInput>): Promise<Variety> {
  return put<Variety>(`${BASE}/varieties/${id}`, input);
}

export function deleteVariety(id: string): Promise<null> {
  return del<null>(`${BASE}/varieties/${id}`);
}

// ---- 员工 ----

export function listEmployees(params: {
  page?: number;
  page_size?: number;
  keyword?: string;
  status?: EmployeeStatus;
}): Promise<PageData<Employee>> {
  return get<PageData<Employee>>(`${BASE}/employees${withQuery(params)}`);
}

export function createEmployee(input: EmployeeInput): Promise<Employee> {
  return post<Employee>(`${BASE}/employees`, input);
}

export function updateEmployee(id: string, input: Partial<EmployeeInput>): Promise<Employee> {
  return put<Employee>(`${BASE}/employees/${id}`, input);
}

export function deleteEmployee(id: string): Promise<null> {
  return del<null>(`${BASE}/employees/${id}`);
}

// ---- 客户 ----

export function listCustomers(params: {
  page?: number;
  page_size?: number;
  keyword?: string;
  type?: CustomerType;
}): Promise<PageData<Customer>> {
  return get<PageData<Customer>>(`${BASE}/customers${withQuery(params)}`);
}

export function createCustomer(input: CustomerInput): Promise<Customer> {
  return post<Customer>(`${BASE}/customers`, input);
}

export function updateCustomer(id: string, input: Partial<CustomerInput>): Promise<Customer> {
  return put<Customer>(`${BASE}/customers/${id}`, input);
}

export function deleteCustomer(id: string): Promise<null> {
  return del<null>(`${BASE}/customers/${id}`);
}