/**
 * 惠农网产地行情列表解析（SSR 页面，无需浏览器）。
 *
 * 真实结构（2026-12 实测）：
 *   <li class="market-list-item">
 *     <a href="/hangqing/cd-..."><span class="time">2026-12-10</span>
 *     <span class="product">沃柑</span><span class="place">广西南宁市武鸣区</span>
 *     <span class="price">2.43元/斤</span></a>
 *   </li>
 * 只取列表页字段；不存原文，只存结构与价格。
 */

import { absoluteUrl, stripTags } from "./html.js";

const ITEM_RE = /<li[^>]*class="[^"]*market-list-item[^"]*"[^>]*>([\s\S]*?)<\/li>/gi;
const SPAN_RE = (cls) => new RegExp(`<span[^>]*class="${cls}"[^>]*>([\\s\\S]*?)</span>`, "i");

/** "2.43元/斤" → { price: 2.43, unit: "元/斤" }；无法解析返回 null。 */
export function parsePrice(text) {
  const m = String(text || "").match(/([\d.]+)\s*([^\d\s]+(?:\/[^\d\s]+)?)/);
  if (!m) return null;
  const value = Number(m[1]);
  if (!Number.isFinite(value)) return null;
  return { price: value, unit: m[2] };
}

/** "2026-12-10" / "2026.12.10" → ISO；解析失败返回 null。 */
export function parseSampleDate(text) {
  const m = String(text || "").match(/(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})/);
  if (!m) return null;
  const d = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])));
  return Number.isNaN(d.getTime()) ? null : d.toISOString();
}

export function parseHuiNongList(html, pageUrl) {
  const items = [];
  for (const match of html.matchAll(ITEM_RE)) {
    const block = match[1];
    const anchor = block.match(/<a[^>]*href="([^"]+)"/i);
    if (!anchor) continue; // 占位行/无详情链接的行丢弃
    const product = stripTags((block.match(SPAN_RE("product")) || [])[1] || "");
    const place = stripTags((block.match(SPAN_RE("place")) || [])[1] || "");
    const priceText = stripTags((block.match(SPAN_RE("price")) || [])[1] || "");
    const timeText = stripTags((block.match(SPAN_RE("time")) || [])[1] || "");
    const parsed = parsePrice(priceText);
    const url = absoluteUrl(anchor[1], pageUrl);
    if (!product || !place || !parsed || !url) continue;
    items.push({
      // 价格类：title 用「产地 品种」便于展示与关键词过滤
      title: `${place} ${product}`,
      source_url: url,
      published_at: parseSampleDate(timeText),
      source_name: "惠农网",
      summary: null,
      region: place,
      variety: product,
      price: parsed.price,
      unit: parsed.unit,
    });
  }
  return items;
}
