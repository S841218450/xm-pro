/**
 * 商务部「商务预报」地方监测（`/cif/listIndex.fhtml?nodeid=10400_10402_10360`）解析。
 *
 * 两级页面（2026-12 实测）：
 * 1. 列表 = POST `/cif/moreReport.fhtml`（nodeId/pageNo/pageSize）返回 JSON：
 *    `{"result":[{"title","publishDate","relpath","keyword":"[广西] [生产资料]","summary"}]}`
 *    全国聚合流，6~50 条/页里本地条目很少 → 只取 `[生产资料]`，区域交给关键词过滤。
 * 2. 正文 = 纯文本段落，化肥价格有两种句式：
 *    省级「本周区内化肥价格2646.39元/吨…其中：氮肥、三元复合肥价格分别为2061.08元/吨、3231.69元/吨」
 *    市级「上周我市化肥价格为3100元/吨…其中，三元复合肥价格为4060元/吨…氮肥价格为2140元/吨」
 */

import { stripTags } from "./html.js";

export const DETAIL_BASE = "https://cif.mofcom.gov.cn/cif/html";

/** 正文里认得的化肥品种（不在表内的（水泥/成品油等）一律丢弃）。 */
const FERTILIZER_NAMES = ["氮肥", "磷肥", "钾肥", "复合肥", "三元复合肥", "尿素"];

/** 标题里取城市：排除「自治区/省/县」字样，且「市」后不能跟「场」（否则「生产资料市场」会被当成城市）。 */
function extractCity(title) {
  const matches = [...String(title || "").matchAll(/([^\s区县族省治市]{2,4})市(?!场)/g)];
  return matches.length ? `${matches[matches.length - 1][1]}市` : null;
}
const CATEGORY_TAG_RE = /\[(生产资料|农副产品)\]/;

/** JSON 列表 → 列表条目（只留 [生产资料]；region 由 keyword/标题推断）。 */
export function parseMofcomLocalList(html, pageUrl) {
  let payload;
  try {
    payload = JSON.parse(html);
  } catch {
    return [];
  }
  const rows = payload && Array.isArray(payload.result) ? payload.result : [];
  const items = [];
  for (const row of rows) {
    const keyword = String(row.keyword || "");
    if (!keyword.includes("生产资料")) continue;
    const title = String(row.title || "").trim();
    const relpath = String(row.relpath || "").trim();
    if (!title || !relpath) continue;
    const provinceMatch = keyword.match(/\[([\u4e00-\u9fa5]{2,8})\]/);
    const city = extractCity(title);
    items.push({
      title,
      source_url: `${DETAIL_BASE}${relpath}`,
      published_at: parseIsoDate(row.publishDate),
      source_name: row.source ? `商务预报·${row.source}` : "商务预报",
      summary: row.summary ? String(row.summary).trim() : null,
      // 区域带在列表条目上：详情只产价格，不重复声明区域（合并时沿用这里）
      region: city || (provinceMatch ? provinceMatch[1] : "地方"),
      category_tag: (keyword.match(CATEGORY_TAG_RE) || [])[1] || null,
    });
  }
  return items;
}

/** 正文 → 化肥价格行（含「化肥」综合价与分品种价）。 */
export function parseMofcomLocalArticle(html, pageUrl) {
  const text = stripTags(html);
  const sampleAt = parsePeriodEnd(text);
  if (!sampleAt) return [];
  const items = [];
  const seen = new Set();

  const push = (variety, price) => {
    if (!FERTILIZER_NAMES.includes(variety) || !Number.isFinite(price) || price <= 0) return;
    if (seen.has(variety)) return;
    seen.add(variety);
    items.push({
      title: `${variety} 地方监测`,
      source_url: pageUrl,
      published_at: sampleAt,
      source_name: "商务预报",
      summary: null,
      variety,
      category: "fertilizer",
      price,
      unit: "元/吨",
    });
  };

  // 分品种句式：A、B价格分别为 X元/吨、Y元/吨（省级）
  const pairRe = /([\u4e00-\u9fa5、]{2,20})价格分别为([\d.]+)元\/吨、([\d.]+)元\/吨/g;
  for (const m of text.matchAll(pairRe)) {
    const names = m[1].split("、").map((n) => n.trim()).filter(Boolean);
    [m[2], m[3]].slice(0, names.length).forEach((v, i) => push(names[i], Number(v)));
  }

  // 分品种句式：A价格为 X元/吨（市级）
  const singleRe = /([\u4e00-\u9fa5]{2,6})价格为([\d.]+)元\/吨/g;
  for (const m of text.matchAll(singleRe)) push(m[1], Number(m[2]));

  // 综合价：化肥价格（为）X元/吨
  const totalMatch = text.match(/化肥价格(?:为)?([\d.]+)元\/吨/);
  if (totalMatch) {
    const price = Number(totalMatch[1]);
    if (Number.isFinite(price) && price > 0) {
      items.push({
        title: "化肥综合价 地方监测",
        source_url: pageUrl,
        published_at: sampleAt,
        source_name: "商务预报",
        summary: null,
        variety: "化肥",
        category: "fertilizer",
        price,
        unit: "元/吨",
      });
    }
  }
  return items;
}

/** "2026-12-14" → ISO；解析失败返回 null（该条按不完整跳过）。 */
export function parseIsoDate(text) {
  const m = String(text || "").match(/(\d{4})-(\d{1,2})-(\d{1,2})/);
  if (!m) return null;
  const d = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])));
  return Number.isNaN(d.getTime()) ? null : d.toISOString();
}

/**
 * 采样时间取「监测期末」：
 * 「（2026年11月30日—12月6日）」→ 12-06；「（2026年11月）」→ 11-30。
 */
export function parsePeriodEnd(text) {
  const range = String(text || "").match(
    /(\d{4})年(\d{1,2})月(\d{1,2})日\s*[—\-–~]+\s*(?:(\d{1,2})月)?(\d{1,2})日/,
  );
  if (range) {
    const year = Number(range[1]);
    const month = Number(range[4] || range[2]);
    const day = Number(range[5]);
    const d = new Date(Date.UTC(year, month - 1, day));
    if (!Number.isNaN(d.getTime())) return d.toISOString();
  }
  const monthOnly = String(text || "").match(/(\d{4})年(\d{1,2})月(?!\d)/);
  if (monthOnly) {
    const year = Number(monthOnly[1]);
    const month = Number(monthOnly[2]);
    const lastDay = new Date(Date.UTC(year, month, 0)).getUTCDate();
    return new Date(Date.UTC(year, month - 1, lastDay)).toISOString();
  }
  return null;
}
