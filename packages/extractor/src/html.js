/** 极简 HTML 工具：无依赖，只做抽取需要的最小集合。 */

const ENTITIES = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: " " };

/** 去掉标签并解码常见实体，压缩空白。 */
export function stripTags(html) {
  if (!html) return "";
  const text = html
    .replace(/<script[\s\S]*?<\/script>/gi, " ")
    .replace(/<style[\s\S]*?<\/style>/gi, " ")
    .replace(/<[^>]+>/g, " ")
    .replace(/&([a-zA-Z]+);/g, (m, name) => ENTITIES[name] ?? m)
    .replace(/\s+/g, " ")
    .trim();
  return text;
}

/** 把相对链接解析成绝对链接；非法 URL 返回 null。 */
export function absoluteUrl(href, base) {
  try {
    return new URL(href, base).href;
  } catch {
    return null;
  }
}

/** 在文本块里找第一个日期（支持 2026-12-10 / 2026.12.08 / 2026年12月10日 / 2026/12/10）。 */
export function findDate(text) {
  // 真实 TRS 站群用点号分隔（2026.12.08），最初实现漏了这种写法
  const m = text.match(/(\d{4})\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})/);
  if (!m) return null;
  const [, y, mo, d] = m;
  const iso = new Date(Date.UTC(Number(y), Number(mo) - 1, Number(d)));
  return Number.isNaN(iso.getTime()) ? null : iso.toISOString();
}
