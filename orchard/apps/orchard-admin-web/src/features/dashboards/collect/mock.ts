// 采集监控 mock（后端 decision.job_run 落地后替换）
export interface CollectChannel {
  id: string;
  name: string;
  desc: string;
  enabled: boolean;
}

export interface JobRunItem {
  id: string;
  time: string;
  channel: string;
  status: "成功" | "失败" | "跳过" | "运行中";
  durationMs: number;
  error?: string;
}

export const collectChannels: CollectChannel[] = [
  { id: "c1", name: "价格采集", desc: "惠农网产地行情 + 农资价格", enabled: true },
  { id: "c2", name: "政策采集", desc: "广西站群政策/通知公告", enabled: true },
  { id: "c3", name: "资讯采集", desc: "行业媒体 RSS / 行情资讯", enabled: false },
];

export const jobRuns: JobRunItem[] = [
  { id: "j1", time: "12-03 05:41", channel: "价格采集", status: "成功", durationMs: 82000 },
  { id: "j2", time: "12-03 07:52", channel: "政策采集", status: "成功", durationMs: 12000 },
  { id: "j3", time: "12-02 07:31", channel: "政策采集", status: "跳过", durationMs: 0 },
  { id: "j4", time: "12-01 05:38", channel: "价格采集", status: "失败", durationMs: 46000, error: "连续 2 次页面提取失败，触发 48h 冷却" },
  { id: "j5", time: "12-01 07:44", channel: "政策采集", status: "成功", durationMs: 9800 },
];
