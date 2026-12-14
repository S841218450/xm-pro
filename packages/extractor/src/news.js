/**
 * 前沿资讯三源列表解析（2026-12 实测，均为静态列表页）。
 *
 * - 农业农村部「最新发布」：`<li class="ztlb"><a href="./202612/t20261211_6490165.htm" title='标题'>…</a><span>2026-12-11</span></li>`
 * - 中国农业农村信息网：`<li class="nxw_list_li">…<p class="con_tit"><a href="./202612/t20261211_8890048.htm" title="标题">…</a></p>…<span class="con_date_span">2026-12-11</span></li>`
 * - 中国农科院要闻：`<li><div class="item"><a href="<uuid>.htm" class="title fs18">标题</a>…<script>date = '2026-12-11T18:44'</script></li>`
 *
 * 只取列表页的标题/链接/日期；正文不入库（只存摘要，不存原文）。
 */

import { absoluteUrl, findDate, stripTags } from "./html.js";

const LI_RE = /<li[^>]*>([\s\S]*?)<\/li>/gi;
const A_RE = /<a[^>]*href=["']([^"']+)["']([^>]*)>([\s\S]*?)<\/a>/i;
const TITLE_ATTR_RE = /title=["']([^"']+)["']/i;
const CAAS_A_RE = /<a[^>]*href=["']([^"']+\.htm)["'][^>]*class=["']title[^"']*["'][^>]*>([\s\S]*?)<\/a>/i;
const CAAS_DATE_RE = /date\s*=\s*'(\d{4}-\d{2}-\d{2})/i;

function addItem(items, seen, item) {
  const url = String(item.source_url || "");
  if (!url || seen.has(url)) return;
  seen.add(url);
  items.push(item);
}

/** 农业农村部列表：`/xw/zxfb/` 的 a 带 title 属性，`/gk/zcfg/` 的不带（取标签内文字）。 */
export function parseMoaList(html, pageUrl) {
  const items = [];
  const seen = new Set();
  for (const block of html.matchAll(LI_RE)) {
    const body = block[1];
    const anchor = body.match(A_RE);
    if (!anchor) continue;
    const date = findDate(stripTags(body));
    if (!date) continue; // 无日期的 li 多是导航，丢掉
    const attr = (anchor[2] || "").match(TITLE_ATTR_RE);
    const title = (attr ? attr[1] : stripTags(anchor[3])).trim();
    if (!title) continue;
    const url = absoluteUrl(anchor[1], pageUrl);
    if (!url) continue;
    addItem(items, seen, {
      title,
      source_url: url,
      published_at: date,
      source_name: "农业农村部",
      summary: null,
    });
  }
  return items;
}

/** 中国农业农村信息网「最新资讯」列表。 */
export function parseAgriList(html, pageUrl) {
  const items = [];
  const seen = new Set();
  for (const block of html.matchAll(LI_RE)) {
    const body = block[1];
    if (!body.includes("nxw_list_li") && !body.includes("con_date_span")) continue;
    const anchor = body.match(A_RE);
    const date = findDate(stripTags(body));
    if (!anchor || !date) continue;
    const attr = (anchor[2] || "").match(TITLE_ATTR_RE);
    const title = (attr ? attr[1] : stripTags(anchor[3])).trim();
    if (!title) continue;
    const url = absoluteUrl(anchor[1], pageUrl);
    if (!url) continue;
    addItem(items, seen, {
      title,
      source_url: url,
      published_at: date,
      source_name: "中国农业农村信息网",
      summary: null,
    });
  }
  return items;
}

/** 中国农科院「要闻」列表：URL 无日期（uuid 命名），日期在行内 script 里。 */
export function parseCaasList(html, pageUrl) {
  const items = [];
  const seen = new Set();
  for (const block of html.matchAll(LI_RE)) {
    const body = block[1];
    const anchor = body.match(CAAS_A_RE);
    const date = body.match(CAAS_DATE_RE);
    if (!anchor || !date) continue;
    const url = absoluteUrl(anchor[1], pageUrl);
    if (!url) continue;
    addItem(items, seen, {
      title: stripTags(anchor[2]),
      source_url: url,
      published_at: findDate(date[1]),
      source_name: "中国农业科学院",
      summary: null,
    });
  }
  return items;
}
