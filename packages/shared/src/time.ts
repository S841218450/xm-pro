/**
 * 时间格式化工具（PC src/utils/timeUtils.ts 平移，行为不变，零依赖）
 * - 默认智能模式：刚刚 / N分钟前 / 今天 HH:mm / 昨天 HH:mm / 今年 M月D日 / 往年 YYYY年M月D日
 * - 也可传入自定义格式模板，占位符：YYYY MM DD HH mm ss
 */

export type TimeInput = Date | number | string;

const pad = (n: number): string => String(n).padStart(2, "0");

function toDate(input: TimeInput): Date | null {
  if (input instanceof Date) {
    return Number.isNaN(input.getTime()) ? null : input;
  }
  if (typeof input === "number") {
    // 10 位视为秒级时间戳，13 位视为毫秒级
    const d = new Date(input < 1e12 ? input * 1000 : input);
    return Number.isNaN(d.getTime()) ? null : d;
  }
  if (!input) return null;
  let s = input.trim();
  if (!/[zZ]$|[+-]\d{2}:?\d{2}$/.test(s)) s += "Z";
  // 归一微秒到毫秒（JS Date 只认 3 位小数，Safari 对更长小数直接 Invalid Date）
  s = s.replace(/\.(\d{3})\d+/, ".$1");
  const d = new Date(s);
  return Number.isNaN(d.getTime()) ? null : d;
}

function isSameDay(a: Date, b: Date): boolean {
  return (
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate()
  );
}

function formatSmart(d: Date, now: Date): string {
  const diffMs = now.getTime() - d.getTime();
  if (diffMs < 60_000) return "刚刚";
  if (diffMs < 3_600_000) return `${Math.floor(diffMs / 60_000)}分钟前`;

  const hhmm = `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  if (isSameDay(d, now)) return hhmm;

  const yesterday = new Date(now);
  yesterday.setDate(now.getDate() - 1);
  if (isSameDay(d, yesterday)) return `昨天 ${hhmm}`;

  if (d.getFullYear() === now.getFullYear()) {
    return `${d.getMonth() + 1}月${d.getDate()}日`;
  }
  return `${d.getFullYear()}年${d.getMonth() + 1}月${d.getDate()}日`;
}

// 自定义格式占位符；token 之间无前缀重叠，可安全整体替换
const TOKENS: Record<string, (d: Date) => string> = {
  YYYY: (d) => String(d.getFullYear()),
  MM: (d) => pad(d.getMonth() + 1),
  DD: (d) => pad(d.getDate()),
  HH: (d) => pad(d.getHours()),
  mm: (d) => pad(d.getMinutes()),
  ss: (d) => pad(d.getSeconds()),
};

/**
 * 格式化时间
 * @param input Date / 时间戳（秒或毫秒）/ 时间字符串
 * @param format 'smart'（默认）或自定义模板，如 'YYYY-MM-DD HH:mm'
 * @returns 格式化结果；无法解析时返回空串，由调用方决定兜底
 */
export function formatTime(input: TimeInput, format: string = "smart"): string {
  const d = toDate(input);
  if (!d) return "";
  if (format === "smart") return formatSmart(d, new Date());

  let out = format;
  for (const [token, fn] of Object.entries(TOKENS)) {
    out = out.replaceAll(token, fn(d));
  }
  return out;
}
