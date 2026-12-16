// 生产经营域 mock：维度为「地块是最小管理单位，作物用品种（种植批次可选）」，不做单树档案。
// 后端 production / harvest / sales 模块落地后由真实接口替换，届时删除本文件。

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

export const teamOptions = ["王强班组", "李芳班组", "赵敏", "陈磊班组"];

export const PLOT_SELECT_OPTIONS = plotOptions.map((plot) => ({
  label: plot.name,
  value: plot.name,
}));
export const VARIETY_SELECT_OPTIONS = varietyOptions.map((variety) => ({
  label: variety.name,
  value: variety.name,
}));
export const TEAM_SELECT_OPTIONS = teamOptions.map((team) => ({ label: team, value: team }));

export const taskTypes = [
  "prune",
  "fertilize",
  "irrigate",
  "spray",
  "bag",
  "harvest",
  "patrol",
] as const;
export type TaskType = (typeof taskTypes)[number];

export const TASK_TYPE_LABEL: Record<TaskType, string> = {
  prune: "修剪",
  fertilize: "施肥",
  irrigate: "灌溉",
  spray: "打药",
  bag: "套袋",
  harvest: "采摘",
  patrol: "巡检",
};

export const TASK_TYPE_OPTIONS = taskTypes.map((type) => ({
  label: TASK_TYPE_LABEL[type],
  value: type,
}));

/* ---------- 生产计划 ---------- */

export type PlanStatus = "planned" | "doing" | "done";

export const PLAN_STATUS_LABEL: Record<PlanStatus, string> = {
  planned: "待开始",
  doing: "执行中",
  done: "已完成",
};

export interface WorkPlanItem {
  id: string;
  title: string;
  season: string;
  plot: string;
  variety: string;
  period: string;
  status: PlanStatus;
}

export const workPlans: WorkPlanItem[] = [
  {
    id: "wp1",
    title: "2026 冬季清园与修剪",
    season: "2026 冬",
    plot: "东区 1 号",
    variety: "红富士",
    period: "12-01 ~ 12-20",
    status: "doing",
  },
  {
    id: "wp2",
    title: "晚熟果分期采收",
    season: "2026 冬",
    plot: "北区 2 号",
    variety: "红富士",
    period: "12-01 ~ 12-15",
    status: "doing",
  },
  {
    id: "wp3",
    title: "秋肥补施与土壤调理",
    season: "2026 秋",
    plot: "西区 1 号",
    variety: "嘎啦",
    period: "11-10 ~ 11-30",
    status: "done",
  },
  {
    id: "wp4",
    title: "新建园区定植准备",
    season: "2026 冬",
    plot: "西区 4 号",
    variety: "秦脆",
    period: "12-20 ~ 12-31",
    status: "planned",
  },
];

/* ---------- 农事任务 ---------- */

export type TaskStatus = "planned" | "assigned" | "doing" | "done" | "canceled";

export const TASK_STATUS_LABEL: Record<TaskStatus, string> = {
  planned: "待开始",
  assigned: "已派工",
  doing: "执行中",
  done: "已完成",
  canceled: "已取消",
};

export interface TaskItem {
  id: string;
  title: string;
  type: TaskType;
  plot: string;
  variety: string;
  assignee: string;
  planTime: string;
  status: TaskStatus;
  note?: string;
}

export const taskList: TaskItem[] = [
  {
    id: "t1",
    title: "东区 3 号 · 套袋补作业",
    type: "bag",
    plot: "东区 3 号",
    variety: "红富士",
    assignee: "王强班组",
    planTime: "12-16 09:00",
    status: "doing",
  },
  {
    id: "t2",
    title: "北区 2 号 · 红富士分级采收",
    type: "harvest",
    plot: "北区 2 号",
    variety: "红富士",
    assignee: "李芳班组",
    planTime: "12-16 14:00",
    status: "assigned",
  },
  {
    id: "t3",
    title: "园区喷灌设备例行巡检",
    type: "patrol",
    plot: "东区 1 号",
    variety: "红富士",
    assignee: "赵敏",
    planTime: "12-16 10:30",
    status: "done",
  },
  {
    id: "t4",
    title: "西区 1 号 · 晚熟品种疏果",
    type: "prune",
    plot: "西区 1 号",
    variety: "嘎啦",
    assignee: "",
    planTime: "12-17 08:30",
    status: "planned",
  },
  {
    id: "t5",
    title: "东区 1 号 · 主干涂白",
    type: "prune",
    plot: "东区 1 号",
    variety: "红富士",
    assignee: "李芳班组",
    planTime: "12-15 13:00",
    status: "done",
  },
  {
    id: "t6",
    title: "西区 4 号 · 定植前土壤消毒",
    type: "spray",
    plot: "西区 4 号",
    variety: "秦脆",
    assignee: "陈磊班组",
    planTime: "12-18 09:00",
    status: "assigned",
  },
  {
    id: "t7",
    title: "东区 3 号 · 霜冻前灌水",
    type: "irrigate",
    plot: "东区 3 号",
    variety: "红富士",
    assignee: "",
    planTime: "12-19 07:00",
    status: "planned",
  },
  {
    id: "t8",
    title: "北区 2 号 · 雨后补施叶面肥",
    type: "fertilize",
    plot: "北区 2 号",
    variety: "红富士",
    assignee: "王强班组",
    planTime: "12-14 10:00",
    status: "canceled",
  },
];

/* ---------- 执行记录 ---------- */

export interface MaterialEntry {
  name: string;
  qty: number;
  unit: string;
}

export interface WorkRecordItem {
  id: string;
  taskTitle: string;
  type: TaskType;
  plot: string;
  variety: string;
  executedAt: string;
  hours: number;
  operator: string;
  materials: MaterialEntry[];
  photos: number;
  note?: string;
  /** 补录记录不覆盖原值，只追加一条 */
  supplemental?: boolean;
}

export const workRecords: WorkRecordItem[] = [
  {
    id: "wr1",
    taskTitle: "园区喷灌设备例行巡检",
    type: "patrol",
    plot: "东区 1 号",
    variety: "红富士",
    executedAt: "12-16 10:30",
    hours: 1.5,
    operator: "赵敏",
    materials: [],
    photos: 2,
    note: "3 号阀门渗水，已紧固",
  },
  {
    id: "wr2",
    taskTitle: "东区 1 号 · 主干涂白",
    type: "prune",
    plot: "东区 1 号",
    variety: "红富士",
    executedAt: "12-15 13:00",
    hours: 4,
    operator: "李芳班组",
    materials: [{ name: "石硫合剂", qty: 8, unit: "kg" }],
    photos: 3,
    note: "完成东半区，西半区顺延至 12-17",
  },
  {
    id: "wr3",
    taskTitle: "东区 3 号 · 套袋补作业",
    type: "bag",
    plot: "东区 3 号",
    variety: "红富士",
    executedAt: "12-15 15:20",
    hours: 2,
    operator: "王强班组",
    materials: [],
    photos: 1,
    supplemental: true,
    note: "补录 12-14 上午漏记的工时",
  },
];

/* ---------- 巡园记录 ---------- */

export type ScoutingSeverity = "low" | "medium" | "high";

export const SCOUTING_SEVERITY_LABEL: Record<ScoutingSeverity, string> = {
  low: "轻微",
  medium: "关注",
  high: "严重",
};

export const SCOUTING_SEVERITY_OPTIONS = (
  Object.keys(SCOUTING_SEVERITY_LABEL) as ScoutingSeverity[]
).map((value) => ({ label: SCOUTING_SEVERITY_LABEL[value], value }));

export interface ScoutingRecordItem {
  id: string;
  plot: string;
  variety: string;
  foundAt: string;
  issueType: string;
  severity: ScoutingSeverity;
  photos: number;
  note?: string;
}

export const scoutingRecords: ScoutingRecordItem[] = [
  {
    id: "sr1",
    plot: "东区 3 号",
    variety: "红富士",
    foundAt: "12-15 16:10",
    issueType: "叶片褐色斑点",
    severity: "medium",
    photos: 2,
    note: "东侧 4 株，疑似褐斑病，建议先取样确认",
  },
  {
    id: "sr2",
    plot: "北区 2 号",
    variety: "红富士",
    foundAt: "12-14 09:40",
    issueType: "果实日灼",
    severity: "low",
    photos: 1,
    note: "外围果少量，暂不干预",
  },
  {
    id: "sr3",
    plot: "西区 1 号",
    variety: "嘎啦",
    foundAt: "12-12 11:05",
    issueType: "红蜘蛛虫情",
    severity: "high",
    photos: 3,
    note: "已标记 2 个地块网格，待安排防治",
  },
];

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
