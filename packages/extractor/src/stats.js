/**
 * 国家统计局「流通领域重要生产资料市场价格变动情况」（旬报）解析。
 *
 * 两级页面（2026-12 实测）：
 * 1. 发布列表页 `<ul><li><a href="./202612/t....html" title='标题'>…</a><span>2026-12-14</span></li>`
 * 2. 正文是 Word 转出的 HTML 表格：`<tr><td>尿素（中小颗粒）</td><td>吨</td><td>1776.9</td>…`
 *
 * 本文件只做「找到旬报」与「抽农资那 5 行」；全国均价、旬频，
 * `sample_at` 取旬末日（上旬 10 日 / 中旬 20 日 / 下旬月末）。
 */

import { absoluteUrl, findDate, stripTags } from "./html.js";

/** 旬报标题特征：用于从整站发布流里挑出目标行。 */
export const REPORT_TITLE_KEYWORD = "流通领域重要生产资料";

/** 只取「八、农业生产资料」下的 5 个品种（前缀匹配，全角括号原文保留在 spec）。 */
const VARIETY_MAP = [
  { prefix: "尿素", variety: "尿素", category: "fertilizer" },
  { prefix: "磷肥", variety: "磷肥", category: "fertilizer" },
  { prefix: "钾肥", variety: "钾肥", category: "fertilizer" },
  { prefix: "复合肥", variety: "复合肥", category: "fertilizer" },
  { prefix: "农药", variety: "草甘膦", category: "pesticide" },
];

const LI_RE = /<li>([\s\S]*?)<\/li>/gi;
const TR_RE = /<tr[^>]*>([\s\S]*?)<\/tr>/gi;
const TD_RE = /<td[^>]*>([\s\S]*?)<\/td>/gi;
const HREF_RE = /<a[^>]*href="([^"]+)"/i;
const TITLE_RE = /<a[^>]*title=(?:"([^"]*)"|'([^']*)')/i;
const SPAN_DATE_RE = /<span>\s*(\d{4}-\d{1,2}-\d{1,2})\s*<\/span>/i;

/** 列表页 → 旬报条目（标题含关键词，带发布日期）。 */
export function parseStatsList(html, pageUrl) {
  const items = [];
  for (const match of html.matchAll(LI_RE)) {
    const block = match[1];
    const href = (block.match(HREF_RE) || [])[1];
    const titleMatch = block.match(TITLE_RE);
    const title = (titleMatch ? titleMatch[1] ?? titleMatch[2] ?? "" : "").trim();
    if (!href || !title.includes(REPORT_TITLE_KEYWORD)) continue;
    const url = absoluteUrl(href, pageUrl);
    if (!url) continue;
    const dateMatch = block.match(SPAN_DATE_RE);
    items.push({
      title,
      source_url: url,
      published_at: dateMatch ? findDate(dateMatch[1]) : null,
      source_name: "国家统计局",
      summary: null,
    });
  }
  return items;
}

/** "2026年12月上旬" → 旬末日 ISO（上旬10日 / 中旬20日 / 下旬月末）。 */
export function parseXunEnd(text) {
  const m = String(text || "").match(/(\d{4})\s*年\s*(\d{1,2})\s*月\s*(上旬|中旬|下旬)/);
  if (!m) return null;
  const year = Number(m[1]);
  const month = Number(m[2]);
  const lastDay = new Date(Date.UTC(year, month, 0)).getUTCDate();
  const day = m[3] === "上旬" ? 10 : m[3] === "中旬" ? 20 : lastDay;
  const d = new Date(Date.UTC(year, month - 1, day));
  return Number.isNaN(d.getTime()) ? null : d.toISOString();
}

/**
 * 正文 tabla → 农资价格行：一条旬报产出多行（表格型，pipeline 会扇出）。
 * 名称取短名（尿素/磷肥/钾肥/复合肥/草甘膦）保证跨期序列连续，
 * 完整名称（含规格）留在 `spec`。
 */
export function parseStatsAgriTable(html, pageUrl) {
  const sampleAt = parseXunEnd(stripTags(html));
  if (!sampleAt) return [];
  const items = [];
  const seen = new Set();
  for (const row of html.matchAll(TR_RE)) {
    const cells = [...row[1].matchAll(TD_RE)].map((c) => stripTags(c[1]));
    if (cells.length < 4) continue;
    const [name, unit, priceText, change] = cells;
    const mapped = VARIETY_MAP.find((v) => name.startsWith(v.prefix));
    if (!mapped || seen.has(mapped.variety)) continue;
    const price = Number(priceText);
    if (!Number.isFinite(price) || price <= 0) continue;
    seen.add(mapped.variety);
    items.push({
      title: `${name} 全国均价`,
      source_url: pageUrl,
      published_at: sampleAt,
      source_name: "国家统计局",
      summary: null,
      region: "全国",
      variety: mapped.variety,
      category: mapped.category,
      spec: name,
      price,
      unit: unit ? `元/${unit}` : "元/吨",
      change: change || null,
    });
  }
  return items;
}
