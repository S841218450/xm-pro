// 系统管理域 mock（后端 sys 模块落地后替换）
export interface AccountItem {
  id: string;
  name: string;
  role: string;
  active: boolean;
  lastLogin: string;
}

export interface PushRecordItem {
  id: string;
  time: string;
  type: "告警" | "日报";
  level: "P0" | "P1" | "P2";
  channel: "飞书" | "企业微信" | "Server酱";
  status: "成功" | "失败";
  content: string;
}

export const accounts: AccountItem[] = [
  { id: "a1", name: "陈果园", role: "管理员", active: true, lastLogin: "12-03 08:12" },
  { id: "a2", name: "赵敏", role: "技术员", active: true, lastLogin: "12-02 17:45" },
  { id: "a3", name: "王强", role: "班组", active: true, lastLogin: "12-01 09:20" },
  { id: "a4", name: "旧账号-实习", role: "访客", active: false, lastLogin: "11-15 10:00" },
];

export const pushRecords: PushRecordItem[] = [
  { id: "p1", time: "12-03 08:30", type: "日报", level: "P2", channel: "飞书", status: "成功", content: "每日行情日报 · 价格概览/新增政策/AI 研判" },
  { id: "p2", time: "12-02 08:30", type: "日报", level: "P2", channel: "飞书", status: "成功", content: "每日行情日报" },
  { id: "p3", time: "12-01 16:20", type: "告警", level: "P1", channel: "飞书", status: "成功", content: "红富士产地价 30 日涨幅超 7%，关注定价窗口" },
  { id: "p4", time: "12-01 05:40", type: "告警", level: "P0", channel: "Server酱", status: "失败", content: "价格采集连续失败触发冷却（重试 2 次未达）" },
];
