// 生产经营域 mock（后端 production/stock 模块落地后替换）
export interface TaskItem {
  id: string;
  title: string;
  plot: string;
  assignee: string;
  time: string;
  status: "planned" | "doing" | "done";
}

export interface HarvestBatchItem {
  id: string;
  batchNo: string;
  plot: string;
  variety: string;
  date: string;
  weightKg: number;
  gradeA: number;
  gradeB: number;
  gradeC: number;
}

export interface SalesLedgerItem {
  id: string;
  customer: string;
  item: string;
  quantityKg: number;
  unitPrice: number;
  date: string;
}

export const taskList: TaskItem[] = [
  { id: "t1", title: "东区 3 号地块 · 套袋补作业", plot: "东区 3 号", assignee: "王强班组", time: "12-03 09:00", status: "doing" },
  { id: "t2", title: "北区 · 红富士分级采收", plot: "北区 2 号", assignee: "李芳班组", time: "12-03 14:00", status: "planned" },
  { id: "t3", title: "喷灌设备例行巡检", plot: "全园", assignee: "赵敏", time: "12-03 10:30", status: "done" },
  { id: "t4", title: "西区晚熟品种疏果", plot: "西区 1 号", assignee: "王强班组", time: "12-05 08:30", status: "planned" },
  { id: "t5", title: "冬季清园 · 主干涂白", plot: "东区 1 号", assignee: "李芳班组", time: "12-02 13:00", status: "done" },
];

export const harvestBatches: HarvestBatchItem[] = [
  { id: "h1", batchNo: "HB-1203-01", plot: "北区 2 号", variety: "红富士", date: "2026-12-03", weightKg: 2140, gradeA: 78, gradeB: 18, gradeC: 4 },
  { id: "h2", batchNo: "HB-1202-02", plot: "东区 3 号", variety: "红富士", date: "2026-12-02", weightKg: 1860, gradeA: 74, gradeB: 21, gradeC: 5 },
  { id: "h3", batchNo: "HB-1201-01", plot: "东区 1 号", variety: "红富士", date: "2026-12-01", weightKg: 2050, gradeA: 80, gradeB: 16, gradeC: 4 },
  { id: "h4", batchNo: "HB-1130-01", plot: "西区 1 号", variety: "嘎啦", date: "2026-11-30", weightKg: 1320, gradeA: 69, gradeB: 24, gradeC: 7 },
];

export const salesRecords: SalesLedgerItem[] = [
  { id: "s1", customer: "南宁海吉星 · 陈记果行", item: "红富士 80# 一二级", quantityKg: 1200, unitPrice: 4.8, date: "2026-12-02" },
  { id: "s2", customer: "市内团购 · 悦生鲜超市", item: "红富士 80# 一级", quantityKg: 300, unitPrice: 5.2, date: "2026-12-01" },
  { id: "s3", customer: "区内批发 · 柳州果批", item: "嘎啦 75#", quantityKg: 800, unitPrice: 3.6, date: "2026-11-30" },
  { id: "s4", customer: "南宁海吉星 · 陈记果行", item: "红富士 80# 一二级", quantityKg: 900, unitPrice: 4.6, date: "2026-11-29" },
];
