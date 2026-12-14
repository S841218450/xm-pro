/**
 * 中肥网（fert.cn）化肥资讯列表解析。
 *
 * 列表页（2026-12 实测，`/11002/` 化肥价格行情）：
 *   <ul class="left-side-items" id="list">
 *     <li><a href="https://www.fert.cn/huafei_vipController.htm?newsid=5811140"><h2>【中肥网】12月第二周钾肥市场周报</h2></a>
 *         <span>来源：中肥网</span><span class="items-left-space">时间：2026-12-11</span></li>
 *
 * 单页约 21 条、无翻页（`index_N` 与「下一页」均不存在），日频新增 1~3 条即可满足。
 * 详情页是 VIP 控制器，只取列表的标题与日期，不抓正文。
 */

import { stripTags } from "./html.js";

const ITEM_RE =
  /<li>\s*<a[^>]*href=["']([^"']+)["'][^>]*>\s*<h2>([\s\S]*?)<\/h2>[\s\S]*?时间：\s*(\d{4}-\d{2}-\d{2})/gi;

export function parseFertList(html, pageUrl) {
  const items = [];
  const seen = new Set();
  for (const m of html.matchAll(ITEM_RE)) {
    const url = m[1].trim();
    const title = stripTags(m[2]);
    if (!url || !title || seen.has(url)) continue;
    seen.add(url);
    items.push({
      title,
      source_url: url,
      published_at: new Date(`${m[3]}T00:00:00Z`).toISOString(),
      source_name: "中肥网",
      summary: null,
    });
  }
  return items;
}
