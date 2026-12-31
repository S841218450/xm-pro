import type { RunOut } from "./types";

export const PAGE_SIZE = 10;
export const RUN_PAGE_SIZE = 10;

export const MODE_LABEL: Record<string, string> = {
  continuous: "持续跟进",
  backfill: "周期补全",
};

export const RUN_STATUS_META: Record<string, { label: string; color: string }> = {
  pending: { label: "排队中", color: "gray" },
  running: { label: "运行中", color: "blue" },
  succeeded: { label: "成功", color: "green" },
  partial_failed: { label: "部分成功", color: "orange" },
  failed: { label: "失败", color: "red" },
  canceled: { label: "已取消", color: "gray" },
};

/** 轮询阶梯（毫秒）：3s → 5s → 8s → 13s → 20s，上限 30s。 */
export const POLL_STEPS: readonly number[] = [3000, 5000, 8000, 13000, 20000];
export const POLL_MAX_DELAY = 30000;
/** 抖动系数在模块加载时定一次：每个标签页不同，避免多开时同一秒一起打接口。
 *  不在 render 里调 Math.random（渲染必须纯净）。 */
export const POLL_JITTER = 0.85 + Math.random() * 0.3;

export const RUN_STATUS_OPTIONS = [
  { label: "全部状态", value: "" },
  { label: "排队中", value: "pending" },
  { label: "运行中", value: "running" },
  { label: "成功", value: "succeeded" },
  { label: "部分成功", value: "partial_failed" },
  { label: "失败", value: "failed" },
  { label: "已取消", value: "canceled" },
];

/** 格式化运行统计为一句摘要。 */
export function statsText(record: RunOut): string {
  const stats = record.stats;
  const fetched = stats?.fetched ?? 0;
  const fresh = stats?.new ?? 0;
  const persisted = stats?.persisted ?? 0;
  return `抓取 ${fetched} · 新增 ${fresh} · 落库 ${persisted}`;
}

export const TERMINATED_LABEL: Record<string, string> = {
  completed: "正常完成",
  empty_page: "空页提前结束",
  no_target: "无抓取目标",
  daily_cap: "触及每日条目上限",
  max_pages: "达到单关键词页数上限",
  repeat_ratio: "重复率过高停止",
  cursor_stalled: "游标停滞（保守判定已翻完）",
  deadline: "达到墙钟上限，提前收尾",
  disabled: "采集中途被关闭（取消）",
  source_exhausted: "评论已取尽（账面=可访问）",
  visibility_gap: "账面多于可访问（平台折叠，非失败）",
  access_limited: "访问受限（重复游标或风控）",
  page_limit: "达到单关键词页数上限",
};

export const FAILURE_KIND_LABEL: Record<string, string> = {
  rate_limited: "限流",
  blocked_login: "登录失效",
  blocked_captcha: "验证码拦截",
  provider_temporary: "临时失败",
  http_error: "HTTP 错误",
  empty: "空页",
};
