// 设计稿联调用 mock 数据（docs/设计/2026-12-03-五大类菜单UI设计稿.html）。
// 后端 decision 模块落地后由真实接口替换，届时删除本文件。

export interface WorkbenchKpi {
  label: string;
  value: string;
  unit?: string;
  chip?: { text: string; tone: "green" | "amber" | "red" | "gray" | "blue" };
  trend?: { text: string; tone: "up" | "down" | "flat" };
}

export interface WorkbenchTask {
  id: string;
  title: string;
  meta: string;
  status: "执行中" | "待开始" | "已完成";
}

export interface AiRecommendation {
  id: string;
  title: string;
  detail: string;
  confidence?: number;
  action: string;
}

export interface PricePoint {
  date: string;
  /** 烟台产地价 */
  local: number;
  /** 全国均价 */
  national: number;
}

export interface PlotYield {
  plot: string;
  harvested: number;
  estimated: number;
}

export interface PlotProgress {
  plot: string;
  percent: number;
  warn: boolean;
}

export const workbenchKpis: WorkbenchKpi[] = [
  { label: "本月产量", value: "18.6", unit: "吨", chip: { text: "采收中", tone: "green" }, trend: { text: "12% 环比上月", tone: "down" } },
  { label: "今日任务完成率", value: "75", unit: "%", trend: { text: "3/4 已完成", tone: "flat" } },
  { label: "红富士 产地价", value: "4.82", unit: "元/斤", trend: { text: "+0.15 较昨日", tone: "up" } },
  { label: "待确认 AI 草稿", value: "2", unit: "条", trend: { text: "用药任务 ×1 · 排产 ×1", tone: "flat" } },
];

export const workbenchTasks: WorkbenchTask[] = [
  { id: "t1", title: "东区 3 号地块 · 套袋补作业", meta: "09:00 – 11:00 · 王强班组 · 进行中", status: "执行中" },
  { id: "t2", title: "北区 · 红富士分级采收", meta: "14:00 – 17:30 · 预估 2.1 吨", status: "待开始" },
  { id: "t3", title: "喷灌设备例行巡检", meta: "10:30 · 已完成 · 赵敏记录", status: "已完成" },
];

export const aiRecommendations: AiRecommendation[] = [
  {
    id: "r1",
    title: "建议本周内完成东区晚熟品种疏果",
    detail: "近期昼夜温差增大，负载过高的地块着色风险上升",
    confidence: 86,
    action: "生成草稿",
  },
  {
    id: "r2",
    title: "红富士产地价连续 3 日上行",
    detail: "建议关注销售台账在途订单的定价窗口",
    confidence: 78,
    action: "查看行情",
  },
];

export const priceSeries: PricePoint[] = [
  { date: "11-04", local: 4.48, national: 4.5 },
  { date: "11-06", local: 4.52, national: 4.53 },
  { date: "11-08", local: 4.49, national: 4.55 },
  { date: "11-10", local: 4.55, national: 4.56 },
  { date: "11-12", local: 4.61, national: 4.58 },
  { date: "11-14", local: 4.58, national: 4.6 },
  { date: "11-16", local: 4.63, national: 4.62 },
  { date: "11-18", local: 4.7, national: 4.63 },
  { date: "11-20", local: 4.66, national: 4.65 },
  { date: "11-22", local: 4.72, national: 4.66 },
  { date: "11-24", local: 4.78, national: 4.68 },
  { date: "11-26", local: 4.75, national: 4.7 },
  { date: "11-28", local: 4.8, national: 4.71 },
  { date: "11-30", local: 4.76, national: 4.72 },
  { date: "12-02", local: 4.82, national: 4.73 },
];

export const plotYields: PlotYield[] = [
  { plot: "东区 1 号", harvested: 12.4, estimated: 8.2 },
  { plot: "东区 3 号", harvested: 10.1, estimated: 6.6 },
  { plot: "北区 2 号", harvested: 13.2, estimated: 3.9 },
  { plot: "西区 1 号", harvested: 8.5, estimated: 5.8 },
  { plot: "西区 4 号", harvested: 7.0, estimated: 4.7 },
];

export const plotProgress: PlotProgress[] = [
  { plot: "北区 2 号", percent: 88, warn: false },
  { plot: "东区 1 号", percent: 74, warn: false },
  { plot: "东区 3 号", percent: 66, warn: false },
  { plot: "西区 1 号", percent: 52, warn: true },
  { plot: "西区 4 号", percent: 41, warn: true },
];
