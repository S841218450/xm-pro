// 生产经营域 mock：仅剩采收批次 / 销售台账两个未接真域。
// 生产经营四页（计划/任务/用药施肥/巡园）已接真实接口，契约类型在 features/business/tasks/types.ts。

export interface PlotRef {
  id: string;
  name: string;
}

export interface VarietyRef {
  id: string;
  name: string;
}

export const plotOptions: PlotRef[] = [
  { id: "p1", name: "东区 1 号" },
  { id: "p2", name: "东区 3 号" },
  { id: "p3", name: "北区 2 号" },
  { id: "p4", name: "西区 1 号" },
  { id: "p5", name: "西区 4 号" },
];

export const varietyOptions: VarietyRef[] = [
  { id: "v1", name: "红富士" },
  { id: "v2", name: "嘎啦" },
  { id: "v3", name: "秦脆" },
];

export const PLOT_SELECT_OPTIONS = plotOptions.map((plot) => ({
  label: plot.name,
  value: plot.name,
}));
export const VARIETY_SELECT_OPTIONS = varietyOptions.map((variety) => ({
  label: variety.name,
  value: variety.name,
}));

/* ---------- 采收批次 ---------- */

export type HarvestStatus = "draft" | "recorded";

export const HARVEST_STATUS_LABEL: Record<HarvestStatus, string> = {
  draft: "草稿",
  recorded: "已记录",
};

export type HarvestGradeCode = "special" | "first" | "second" | "reject";

export const HARVEST_GRADE_LABEL: Record<HarvestGradeCode, string> = {
  special: "特级",
  first: "一级",
  second: "二级",
  reject: "次果",
};

export interface HarvestGradeItem {
  grade: HarvestGradeCode;
  weightKg: number;
}

export interface QualityCheck {
  sugarContent?: number;
  appearance?: string;
  reportUrl?: string;
}

export interface HarvestBatchItem {
  id: string;
  batchNo: string;
  plot: string;
  variety: string;
  date: string;
  totalWeightKg: number;
  grades: HarvestGradeItem[];
  quality?: QualityCheck;
  remark?: string;
  status: HarvestStatus;
}

export const harvestBatches: HarvestBatchItem[] = [
  {
    id: "h1",
    batchNo: "HB-1203-01",
    plot: "北区 2 号",
    variety: "红富士",
    date: "2026-12-03",
    totalWeightKg: 2140,
    grades: [
      { grade: "special", weightKg: 680 },
      { grade: "first", weightKg: 980 },
      { grade: "second", weightKg: 400 },
      { grade: "reject", weightKg: 80 },
    ],
    quality: { sugarContent: 15.2, appearance: "着色均匀", reportUrl: "oss://reports/hb-1203-01.pdf" },
    status: "recorded",
  },
  {
    id: "h2",
    batchNo: "HB-1202-02",
    plot: "东区 3 号",
    variety: "红富士",
    date: "2026-12-02",
    totalWeightKg: 1860,
    grades: [
      { grade: "special", weightKg: 540 },
      { grade: "first", weightKg: 840 },
      { grade: "second", weightKg: 390 },
      { grade: "reject", weightKg: 90 },
    ],
    status: "recorded",
  },
  {
    id: "h3",
    batchNo: "HB-1201-01",
    plot: "东区 1 号",
    variety: "红富士",
    date: "2026-12-01",
    totalWeightKg: 2050,
    grades: [
      { grade: "special", weightKg: 700 },
      { grade: "first", weightKg: 920 },
      { grade: "second", weightKg: 350 },
      { grade: "reject", weightKg: 80 },
    ],
    quality: { sugarContent: 14.8, appearance: "果面洁净" },
    status: "recorded",
  },
  {
    id: "h4",
    batchNo: "HB-1130-01",
    plot: "西区 1 号",
    variety: "嘎啦",
    date: "2026-11-30",
    totalWeightKg: 1320,
    grades: [
      { grade: "special", weightKg: 310 },
      { grade: "first", weightKg: 610 },
      { grade: "second", weightKg: 320 },
    ],
    remark: "次果 70kg 未单独称重，损耗计入备注",
    status: "recorded",
  },
];

/* ---------- 销售台账 ---------- */

export type SettleMethod = "cash" | "transfer" | "credit";

export const SETTLE_METHOD_LABEL: Record<SettleMethod, string> = {
  cash: "现金",
  transfer: "转账",
  credit: "赊账",
};

export type SalesChannel = "wholesale" | "group" | "ecommerce" | "direct";

export const SALES_CHANNEL_LABEL: Record<SalesChannel, string> = {
  wholesale: "批发",
  group: "团购",
  ecommerce: "电商",
  direct: "直客",
};

export type SalesStatus = "recorded" | "settled" | "canceled";

export const SALES_STATUS_LABEL: Record<SalesStatus, string> = {
  recorded: "已记录",
  settled: "已收款",
  canceled: "已作废",
};

export interface SalesItem {
  itemName: string;
  grade: string;
  qtyKg: number;
  unitPrice: number;
}

export interface SalesOrderItem {
  id: string;
  orderNo: string;
  customer: string;
  channel: SalesChannel;
  occurredAt: string;
  items: SalesItem[];
  settleMethod: SettleMethod;
  status: SalesStatus;
  remark?: string;
}

export const salesOrders: SalesOrderItem[] = [
  {
    id: "s1",
    orderNo: "XS-20261202-01",
    customer: "南宁海吉星 · 陈记果行",
    channel: "wholesale",
    occurredAt: "2026-12-02",
    items: [{ itemName: "红富士", grade: "一二级", qtyKg: 1200, unitPrice: 4.8 }],
    settleMethod: "transfer",
    status: "settled",
  },
  {
    id: "s2",
    orderNo: "XS-20261201-01",
    customer: "市内团购 · 悦生鲜超市",
    channel: "group",
    occurredAt: "2026-12-01",
    items: [{ itemName: "红富士", grade: "一级", qtyKg: 300, unitPrice: 5.2 }],
    settleMethod: "cash",
    status: "recorded",
  },
  {
    id: "s3",
    orderNo: "XS-20261130-01",
    customer: "区内批发 · 柳州果批",
    channel: "wholesale",
    occurredAt: "2026-11-30",
    items: [{ itemName: "嘎啦", grade: "75#", qtyKg: 800, unitPrice: 3.6 }],
    settleMethod: "credit",
    status: "recorded",
  },
  {
    id: "s4",
    orderNo: "XS-20261129-01",
    customer: "南宁海吉星 · 陈记果行",
    channel: "wholesale",
    occurredAt: "2026-11-29",
    items: [{ itemName: "红富士", grade: "一二级", qtyKg: 900, unitPrice: 4.6 }],
    settleMethod: "transfer",
    status: "canceled",
    remark: "单价录错，已作废待重开",
  },
];
