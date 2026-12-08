// 采集管理 mock（批 1 仅定 UI/信息架构；批 3 后端落地后替换为真实接口）
// 数据契约对齐 docs/决策/2026-12-05-采集模块重构-管理台四页与全程可追溯.md §1.1

/* ---------- 数据源健康（工作台） ---------- */
export type WorkerStatus = "正常" | "限流冷却" | "故障" | "停用";

export interface WorkerHealth {
  id: string;
  name: string;
  todayCount: number;
  successRate: number; // %
  lastSuccessAt: string;
  status: WorkerStatus;
}

export const workerHealths: WorkerHealth[] = [
  { id: "agri-price", name: "农资价格", todayCount: 0, successRate: 58, lastSuccessAt: "12-04 05:40", status: "故障" },
  { id: "origin-price", name: "产地价格", todayCount: 126, successRate: 93, lastSuccessAt: "12-05 07:30", status: "限流冷却" },
  { id: "policy", name: "政策", todayCount: 42, successRate: 97, lastSuccessAt: "12-05 08:10", status: "正常" },
  { id: "news", name: "资讯", todayCount: 88, successRate: 95, lastSuccessAt: "12-05 07:52", status: "正常" },
  { id: "weather", name: "气象预警", todayCount: 6, successRate: 100, lastSuccessAt: "12-05 06:00", status: "正常" },
];

/* ---------- 告警 ---------- */
export type AlertLevel = "P0" | "P1" | "P2";

export interface CollectAlert {
  id: string;
  level: AlertLevel;
  title: string;
  detail: string;
  time: string;
}

export const collectAlerts: CollectAlert[] = [
  { id: "a1", level: "P0", title: "农资价采集连续 3 轮失败", detail: "京东联盟 API 鉴权过期，authorize 接口返回 401", time: "12-05 06:12" },
  { id: "a2", level: "P1", title: "广西站群解析命中率骤降", detail: "TRS 通用解析器命中率 92% → 41%，疑似站点改版", time: "12-05 08:14" },
  { id: "a3", level: "P1", title: "产地价 Playwright 源触发限流冷却", detail: "惠农网列表页触发风控，进入 48h 冷却窗口", time: "12-04 21:03" },
  { id: "a4", level: "P2", title: "资讯源 RSS 超时重试", detail: "行业媒体聚合 RSS 超时，重试 2 次后成功", time: "12-05 07:52" },
];

/* ---------- 清洗漏斗（总体 + 单次，同一契约） ---------- */
export interface FunnelLayer {
  key: "l1" | "l2" | "l3";
  label: string;
  count: number;
  /** 该层向下流失构成（L1→L2：解析失败/规则过滤/去重；L2→L3：无效内容挂在 filtered） */
  drop: { parse: number; filtered: number; duplicated: number };
}

export interface FunnelData {
  /** 当前筛选说明（时间窗 / 数据源 / 任务号） */
  scope: string;
  layers: FunnelLayer[];
}

export type FunnelWindow = "24h" | "7d" | "30d";

export const funnelByWindow: Record<FunnelWindow, FunnelData> = {
  "24h": {
    scope: "近 24 小时 · 全部数据源",
    layers: [
      { key: "l1", label: "L1 初始数据", count: 386, drop: { parse: 18, filtered: 62, duplicated: 24 } },
      { key: "l2", label: "L2 过滤去重后", count: 282, drop: { parse: 0, filtered: 7, duplicated: 0 } },
      { key: "l3", label: "L3 最终入库", count: 275, drop: { parse: 0, filtered: 0, duplicated: 0 } },
    ],
  },
  "7d": {
    scope: "近 7 日 · 全部数据源",
    layers: [
      { key: "l1", label: "L1 初始数据", count: 2431, drop: { parse: 96, filtered: 588, duplicated: 217 } },
      { key: "l2", label: "L2 过滤去重后", count: 1530, drop: { parse: 0, filtered: 38, duplicated: 0 } },
      { key: "l3", label: "L3 最终入库", count: 1492, drop: { parse: 0, filtered: 0, duplicated: 0 } },
    ],
  },
  "30d": {
    scope: "近 30 日 · 全部数据源",
    layers: [
      { key: "l1", label: "L1 初始数据", count: 10240, drop: { parse: 431, filtered: 2718, duplicated: 933 } },
      { key: "l2", label: "L2 过滤去重后", count: 6158, drop: { parse: 0, filtered: 152, duplicated: 0 } },
      { key: "l3", label: "L3 最终入库", count: 6006, drop: { parse: 0, filtered: 0, duplicated: 0 } },
    ],
  },
};

/* ---------- 漏斗下钻明细 ---------- */
export type DropReason = "解析失败" | "规则命中" | "去重命中" | "通过";

export interface FunnelDetailRow {
  id: string;
  title: string;
  source: string;
  time: string;
  type?: "价格" | "政策" | "资讯";
  /** 仅 L1：剔除原因（通过的行也展示「通过」） */
  dropReason?: DropReason;
  /** 命中的规则版本徽标（规则命中/去重时） */
  ruleVersion?: string;
  /** L3：记录版本 + 源配置版本 */
  recordVersion?: string;
  configVersion?: string;
  rawKey?: string;
  sha256?: string;
}

export const funnelDetailRows: FunnelDetailRow[] = [
  { id: "d01", title: "关于做好 2026 年柑橘黄龙病冬季防控工作的通知", source: "广西农业农村厅", time: "12-05 08:10", type: "政策", dropReason: "通过" },
  { id: "d02", title: "南宁水果批发市场价格行情（12 月第 1 周）", source: "pfsc 南宁批发价", time: "12-05 07:30", type: "价格", dropReason: "通过" },
  { id: "d03", title: "农业农村部：稳定农资市场价格秩序", source: "农业农村部", time: "12-05 06:40", type: "政策", dropReason: "规则命中", ruleVersion: "规则 V12" },
  { id: "d04", title: "2026 年全国水果产量预测分析", source: "行业媒体 RSS", time: "12-05 07:52", type: "资讯", dropReason: "去重命中", ruleVersion: "去重 V3" },
  { id: "d05", title: "（页面结构异常）xxgk 公开目录第 3 页", source: "广西站群·南宁农业", time: "12-05 06:20", dropReason: "解析失败" },
  { id: "d06", title: "沃柑产地收购价日报（灵山县）", source: "惠农网", time: "12-04 21:05", type: "价格", dropReason: "通过" },
  { id: "d07", title: "财政部下达农业生产防灾救灾资金", source: "财政部", time: "12-04 15:30", type: "政策", dropReason: "去重命中", ruleVersion: "去重 V3" },
  { id: "d08", title: "海南香蕉价格短期波动点评", source: "行业媒体 RSS", time: "12-04 14:10", type: "资讯", dropReason: "规则命中", ruleVersion: "规则 V12" },
];

/* ---------- 工作台图表数据 ---------- */
export interface TrendPoint {
  date: string;
  /** 原始采集量（raw 候选） */
  raw: number;
  /** 清洗入库量 */
  cleaned: number;
}

export const trend7d: TrendPoint[] = [
  { date: "11-29", raw: 318, cleaned: 196 },
  { date: "11-30", raw: 342, cleaned: 214 },
  { date: "12-01", raw: 386, cleaned: 238 },
  { date: "12-02", raw: 296, cleaned: 180 },
  { date: "12-03", raw: 360, cleaned: 222 },
  { date: "12-04", raw: 402, cleaned: 246 },
  { date: "12-05", raw: 374, cleaned: 262 },
];

export interface HitRatePoint {
  date: string;
  rate: number;
}

/** TRS 通用解析器命中率（对"源改版"最敏感，先于报错的故障信号） */
export const hitRates: HitRatePoint[] = [
  { date: "11-29", rate: 92 },
  { date: "11-30", rate: 90 },
  { date: "12-01", rate: 89 },
  { date: "12-02", rate: 91 },
  { date: "12-03", rate: 88 },
  { date: "12-04", rate: 44 },
  { date: "12-05", rate: 41 },
];

export interface SourceToday {
  name: string;
  count: number;
}

export const sourceToday: SourceToday[] = [
  { name: "产地价", count: 126 },
  { name: "资讯", count: 88 },
  { name: "政策", count: 42 },
  { name: "气象", count: 6 },
  { name: "农资价", count: 0 },
];

export interface WorkbenchKpi {
  label: string;
  value: string;
  unit?: string;
  trend?: string;
  trendDir?: "up" | "down";
  sub: string;
}

export const workbenchKpis: WorkbenchKpi[] = [
  { label: "今日新增入库", value: "262", unit: "条", trend: "12%", trendDir: "up", sub: "环比昨日" },
  { label: "近 7 日采集成功率", value: "91", unit: "%", trend: "3%", trendDir: "down", sub: "环比上周" },
  { label: "漏斗总留存（7d）", value: "61.4", unit: "%", sub: "2431 → 1492" },
  { label: "冷却 / 停用源", value: "2", unit: "个", sub: "产地价冷却 · 京东联盟停用" },
];

/* ---------- 采集任务 ---------- */
export type TaskStatus = "排队" | "运行" | "成功" | "失败" | "冷却跳过";
export type TriggerType = "定时" | "手动";

export interface CollectTask {
  id: string;
  taskId: string;
  source: string;
  worker: string;
  trigger: TriggerType;
  status: TaskStatus;
  durationMs: number;
  retries: number;
  enqueuedAt: string;
  /** 增量统计：本轮新增 / 内容更新 / 未变化跳过 */
  stats?: { added: number; updated: number; skipped: number };
}

export const collectTasks: CollectTask[] = [
  { id: "t1", taskId: "T-1205-0830-01", source: "广西农业农村厅", worker: "政策 Worker", trigger: "定时", status: "成功", durationMs: 9600, retries: 0, enqueuedAt: "12-05 08:30", stats: { added: 18, updated: 3, skipped: 156 } },
  { id: "t2", taskId: "T-1205-0750-02", source: "行业媒体 RSS", worker: "资讯 Worker", trigger: "定时", status: "成功", durationMs: 12400, retries: 2, enqueuedAt: "12-05 07:50", stats: { added: 24, updated: 0, skipped: 61 } },
  { id: "t3", taskId: "T-1205-0730-03", source: "惠农网产地行情", worker: "产地价 Worker", trigger: "定时", status: "冷却跳过", durationMs: 0, retries: 0, enqueuedAt: "12-05 07:30" },
  { id: "t4", taskId: "T-1205-0640-04", source: "农业农村部政策文件", worker: "政策 Worker", trigger: "手动", status: "成功", durationMs: 8300, retries: 0, enqueuedAt: "12-05 06:40", stats: { added: 5, updated: 1, skipped: 42 } },
  { id: "t5", taskId: "T-1205-0610-05", source: "京东联盟商品价", worker: "农资价 Worker", trigger: "定时", status: "失败", durationMs: 15200, retries: 3, enqueuedAt: "12-05 06:10" },
  { id: "t6", taskId: "T-1204-2105-06", source: "惠农网产地行情", worker: "产地价 Worker", trigger: "定时", status: "成功", durationMs: 46300, retries: 1, enqueuedAt: "12-04 21:05", stats: { added: 96, updated: 6, skipped: 320 } },
  { id: "t7", taskId: "T-1204-1800-07", source: "中央气象台预警", worker: "气象 Worker", trigger: "定时", status: "成功", durationMs: 4100, retries: 0, enqueuedAt: "12-04 18:00", stats: { added: 2, updated: 0, skipped: 0 } },
];

export interface TaskRunEvent {
  time: string;
  event: string;
  detail: string;
}

export interface RiskEvent {
  time: string;
  type: string;
  detail: string;
}

export interface TaskDetail {
  taskId: string;
  timeline: TaskRunEvent[];
  riskEvents: RiskEvent[];
  funnel: FunnelData;
}

export const taskDetailOf = (taskId: string): TaskDetail => ({
  taskId,
  timeline: [
    { time: "12-05 08:30:02", event: "入队", detail: "ARQ info 队列 · 定时窗口触发" },
    { time: "12-05 08:30:04", event: "取号", detail: "获取代理出口 + 固化配置快照（源配置 V3 / 规则 V12）" },
    { time: "12-05 08:30:05", event: "开始", detail: "列表页按时间倒序遍历，命中已见集合 156 条" },
    { time: "12-05 08:30:48", event: "结束", detail: "成功 · 原始响应体 21 条归档 OSS" },
  ],
  riskEvents: [
    { time: "12-05 08:30:41", type: "限速", detail: "请求间隔自动放宽至 8s（连续 429 计数 ≥ 3）" },
  ],
  funnel: {
    scope: `任务 ${taskId} · 广西农业农村厅`,
    layers: [
      { key: "l1", label: "L1 初始数据", count: 21, drop: { parse: 1, filtered: 8, duplicated: 4 } },
      { key: "l2", label: "L2 过滤去重后", count: 8, drop: { parse: 0, filtered: 2, duplicated: 0 } },
      { key: "l3", label: "L3 最终入库", count: 6, drop: { parse: 0, filtered: 0, duplicated: 0 } },
    ],
  },
});

/* ---------- 入库记录 ---------- */
export interface CollectRecord {
  id: string;
  type: "价格" | "政策" | "资讯";
  summary: string;
  sourceUrl: string;
  collectedAt: string;
  rawKey: string;
  sha256: string;
  recordVersion: string;
  configVersion: string;
  ruleVersion: string;
}

export const collectRecords: CollectRecord[] = [
  { id: "r1", type: "价格", summary: "沃柑 灵山 产地收购价 4.6 元/kg（+0.2）", sourceUrl: "https://hnnn.cn/quote/88214", collectedAt: "12-05 07:35", rawKey: "oss://raw/hnnn/2026/12/05/88214.html.zst", sha256: "9f2c41…a17e", recordVersion: "记录 V2", configVersion: "源配置 V3", ruleVersion: "规则 V12" },
  { id: "r2", type: "政策", summary: "关于做好 2026 年柑橘黄龙病冬季防控工作的通知", sourceUrl: "https://nynct.gxzf.gov.cn/zwgk/4512.shtml", collectedAt: "12-05 08:31", rawKey: "oss://raw/nynct/2026/12/05/4512.shtml.zst", sha256: "3b8d92…0f4c", recordVersion: "记录 V1", configVersion: "源配置 V3", ruleVersion: "规则 V12" },
  { id: "r3", type: "价格", summary: "南宁水果批发市场 沃柑批发均价 5.2 元/kg", sourceUrl: "pfsc://manual/nanning/20261205", collectedAt: "12-05 07:32", rawKey: "oss://raw/pfsc/2026/12/05/manual-1205.json.zst", sha256: "c1a07d…b923", recordVersion: "记录 V1", configVersion: "人工录入", ruleVersion: "规则 V12" },
  { id: "r4", type: "资讯", summary: "全国水果批发市场周度行情综述（第 49 周）", sourceUrl: "https://media.example.com/weekly/49", collectedAt: "12-05 07:55", rawKey: "oss://raw/media/2026/12/05/w49.xml.zst", sha256: "77e3b0…41d9", recordVersion: "记录 V1", configVersion: "源配置 V2", ruleVersion: "规则 V12" },
  { id: "r5", type: "政策", summary: "农业农村部：稳定农资市场价格秩序（内容更新）", sourceUrl: "https://moa.gov.cn/gk/11208.htm", collectedAt: "12-05 06:42", rawKey: "oss://raw/moa/2026/12/05/11208-v2.htm.zst", sha256: "5d0f6a…cc82", recordVersion: "记录 V2", configVersion: "源配置 V3", ruleVersion: "规则 V12" },
  { id: "r6", type: "资讯", summary: "寒潮预警：桂北果树防冻应对要点", sourceUrl: "https://media.example.com/news/90217", collectedAt: "12-04 22:10", rawKey: "oss://raw/media/2026/12/04/90217.xml.zst", sha256: "e84a13…7f60", recordVersion: "记录 V1", configVersion: "源配置 V2", ruleVersion: "规则 V11" },
];

/* ---------- 采集器（数据源） ---------- */
export type SourceType = "TRS 静态" | "RSS" | "Playwright" | "API";

export interface CollectSource {
  id: string;
  name: string;
  type: SourceType;
  queue: "info" | "browser";
  enabled: boolean;
  probeOk: boolean;
  lastProbe: string;
  configVersion: string;
  /** 采集参数（每源独立） */
  window: string;
  concurrency: number;
  rateLimit: string;
  timeoutS: number;
  retries: number;
  /** Playwright 源兜底开关 */
  fallback?: boolean;
  /** 不提供自动采集配置（验证码红线），仅人工录入 */
  manualOnly?: boolean;
}

export const collectSources: CollectSource[] = [
  { id: "s1", name: "广西农业农村厅·通知公告", type: "TRS 静态", queue: "info", enabled: true, probeOk: true, lastProbe: "12-05 08:00", configVersion: "源配置 V3", window: "每日 06:00 / 08:30", concurrency: 2, rateLimit: "≥ 5s/请求", timeoutS: 20, retries: 2 },
  { id: "s2", name: "农业农村部·政策文件", type: "TRS 静态", queue: "info", enabled: true, probeOk: true, lastProbe: "12-05 08:00", configVersion: "源配置 V3", window: "每日 06:30", concurrency: 2, rateLimit: "≥ 5s/请求", timeoutS: 20, retries: 2 },
  { id: "s3", name: "广西站群·南宁农业", type: "TRS 静态", queue: "info", enabled: true, probeOk: false, lastProbe: "12-05 06:20（超时）", configVersion: "源配置 V2", window: "每日 07:00", concurrency: 1, rateLimit: "≥ 8s/请求", timeoutS: 30, retries: 3 },
  { id: "s4", name: "行业媒体 RSS 聚合", type: "RSS", queue: "info", enabled: true, probeOk: true, lastProbe: "12-05 07:50", configVersion: "源配置 V2", window: "每日 07:50 / 13:00", concurrency: 3, rateLimit: "≥ 2s/请求", timeoutS: 15, retries: 2 },
  { id: "s5", name: "惠农网产地行情", type: "Playwright", queue: "browser", enabled: true, probeOk: true, lastProbe: "12-04 21:00", configVersion: "源配置 V4", window: "每日 07:30 / 21:05（限频）", concurrency: 1, rateLimit: "≥ 10s/请求", timeoutS: 45, retries: 1, fallback: true },
  { id: "s6", name: "京东联盟商品价", type: "API", queue: "info", enabled: false, probeOk: false, lastProbe: "12-05 06:12（401）", configVersion: "源配置 V1", window: "每日 06:10", concurrency: 2, rateLimit: "按 API 配额", timeoutS: 15, retries: 3 },
  { id: "s7", name: "pfsc 南宁批发价", type: "API", queue: "info", enabled: true, probeOk: true, lastProbe: "12-05 07:30（人工）", configVersion: "人工录入", window: "工作日 07:30", concurrency: 0, rateLimit: "-", timeoutS: 0, retries: 0, manualOnly: true },
];

/* ---------- 过滤规则与关键词 ---------- */
export type KeywordCategory = "品种" | "产区" | "农资品类" | "政策主题";

export interface KeywordGroup {
  id: string;
  name: string;
  category: KeywordCategory;
  words: string[];
  scope: string;
  enabled: boolean;
  version: string;
}

export const keywordGroups: KeywordGroup[] = [
  { id: "k1", name: "柑橘品种", category: "品种", words: ["柑橘", "沃柑", "砂糖橘", "橙"], scope: "全部数据源", enabled: true, version: "规则 V12" },
  { id: "k2", name: "广西产区", category: "产区", words: ["广西", "南宁", "灵山", "武鸣"], scope: "全部数据源", enabled: true, version: "规则 V12" },
  { id: "k3", name: "农资品类", category: "农资品类", words: ["化肥", "农药", "有机肥", "农膜"], scope: "农资价 Worker", enabled: true, version: "规则 V9" },
  { id: "k4", name: "政策主题", category: "政策主题", words: ["防控", "补贴", "价格秩序", "防灾救灾"], scope: "政策 Worker", enabled: true, version: "规则 V12" },
];

export interface FilterRule {
  id: string;
  mode: "包含" | "排除";
  target: "标题" | "URL" | "来源域";
  pattern: string;
  scope: string;
  builtin: boolean;
  enabled: boolean;
  version: string;
}

export const filterRules: FilterRule[] = [
  { id: "f1", mode: "排除", target: "URL", pattern: "/robots 敏感路径（login/admin/api）", scope: "全部数据源", builtin: true, enabled: true, version: "内置" },
  { id: "f2", mode: "排除", target: "标题", pattern: "招聘 | 培训班 | 会议通知", scope: "政策 Worker", builtin: false, enabled: true, version: "规则 V12" },
  { id: "f3", mode: "包含", target: "标题", pattern: "价格 | 行情 | 批发 | 收购价", scope: "价格类 Worker", builtin: false, enabled: true, version: "规则 V11" },
  { id: "f4", mode: "排除", target: "来源域", pattern: "*.b2b 广告位域名", scope: "资讯 Worker", builtin: false, enabled: true, version: "规则 V10" },
  { id: "f5", mode: "排除", target: "URL", pattern: "index_1.shtml（封面页）", scope: "广西站群", builtin: false, enabled: true, version: "规则 V12" },
];

export interface WhitelistSite {
  id: string;
  name: string;
  domain: string;
  parser: string;
  enabled: boolean;
}

export const whitelistSites: WhitelistSite[] = [
  { id: "w1", name: "广西农业农村厅", domain: "nynct.gxzf.gov.cn", parser: "TRS 通用解析器", enabled: true },
  { id: "w2", name: "南宁市农业农村局", domain: "nynyj.nn.gov.cn", parser: "TRS 通用解析器", enabled: true },
  { id: "w3", name: "农业农村部", domain: "moa.gov.cn", parser: "TRS 通用解析器", enabled: true },
  { id: "w4", name: "广西政府门户（农业栏目）", domain: "www.gxzf.gov.cn", parser: "TRS 通用解析器", enabled: false },
];

export interface DedupRule {
  urlNormalize: string[];
  titleSimilarity: number;
  version: string;
}

export const dedupRule: DedupRule = {
  urlNormalize: ["去 utm_* 与 tracking 参数", "统一 https/http", "去末尾 index.html", "去末尾 #fragment"],
  titleSimilarity: 0.92,
  version: "去重 V3",
};
