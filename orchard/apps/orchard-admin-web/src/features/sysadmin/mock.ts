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

export type PushChannelId = "feishu" | "wecom" | "serverchan";

export interface PushChannel {
  id: PushChannelId;
  name: "飞书" | "企业微信" | "Server酱";
  desc: string;
  endpointLabel: string;
  endpoint: string;
  secretLabel?: string;
  secret?: string;
  enabled: boolean;
  lastTest: string | null;
}

export const pushChannels: PushChannel[] = [
  {
    id: "feishu",
    name: "飞书",
    desc: "自定义机器人群推送，主渠道；支持 @ 提醒",
    endpointLabel: "Webhook 地址",
    endpoint: "https://open.feishu.cn/open-apis/bot/v2/hook/xxxxxxxx-xxxx-xxxx",
    secretLabel: "加签密钥",
    secret: "SECKEY-DEV-XXXX",
    enabled: true,
    lastTest: "12-03 09:12 · 成功",
  },
  {
    id: "wecom",
    name: "企业微信",
    desc: "企业微信群机器人，备用渠道",
    endpointLabel: "Webhook Key",
    endpoint: "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=xxxxxxxx",
    enabled: false,
    lastTest: null,
  },
  {
    id: "serverchan",
    name: "Server酱",
    desc: "个人微信服务号提醒，P0 告警兜底",
    endpointLabel: "SendKey",
    endpoint: "SCT-XXXXXXXXXXXXXXXXXXXXXXXX",
    enabled: true,
    lastTest: "12-01 05:41 · 失败（密钥过期）",
  },
];

export interface PushRule {
  id: string;
  event: string;
  desc: string;
  minLevel: "P0" | "P1" | "P2";
  channels: PushRecordItem["channel"][];
  enabled: boolean;
}

export const pushRules: PushRule[] = [
  { id: "r1", event: "P0 级告警", desc: "采集中断/支付异常等需立即人工介入", minLevel: "P0", channels: ["飞书", "Server酱"], enabled: true },
  { id: "r2", event: "P1 级告警", desc: "价格异动、库存低于安全水位", minLevel: "P1", channels: ["飞书"], enabled: true },
  { id: "r3", event: "P2 级提醒", desc: "任务逾期、AI 草稿待确认等普通提醒", minLevel: "P2", channels: ["飞书"], enabled: false },
  { id: "r4", event: "每日行情日报", desc: "每天 08:30 推送价格概览/政策/AI 研判", minLevel: "P2", channels: ["飞书"], enabled: true },
];
