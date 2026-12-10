/**
 * TRS 站群列表页解析（广西政务体系）。
 *
 * 列表页结构（index.shtml / index_N.shtml）：
 *   <ul class="list"><li><a href="./t20261210_12345.shtml">标题</a><span>2026-12-10</span></li></ul>
 * 只取列表页的标题/链接/日期；详情页正文不在本函数职责内（只存摘要，不存原文）。
 */

import { absoluteUrl, findDate, stripTags } from "./html.js";

const LI_RE = /<li[^>]*>([\s\S]*?)<\/li>/gi;
const A_RE = /<a[^>]*href=["']([^"']+)["'][^>]*>([\s\S]*?)<\/a>/i;

export function parseGovList(html, pageUrl) {
  const items = [];
  const seen = new Set();
  for (const match of html.matchAll(LI_RE)) {
    const block = match[1];
    const anchor = block.match(A_RE);
    if (!anchor) continue;
    const [, href, inner] = anchor;
    const title = stripTags(inner);
    if (!title) continue;
    const url = absoluteUrl(href, pageUrl);
    if (!url || seen.has(url)) continue;
    seen.add(url);
    items.push({
      title,
      source_url: url,
      published_at: findDate(stripTags(block)),
      source_name: new URL(pageUrl).host,
      summary: null,
    });
  }
  return items;
}
