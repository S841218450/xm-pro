/**
 * B 站 wbi/search/type 视频搜索 JSON 解析（批次 A1，2026-12-31 实测匿名可调）。
 *
 * 响应：{code:0, data:{result:[{type:"video", bvid, aid, title, author, pubdate,
 *   description, play, video_review, duration, tag, …}], numPages, numResults}}
 * title 带 `<em class="keyword">` 高亮标签，入库前剥掉；code 非 0（风控/参数错）
 * 返回空数组，交由「空页熔断」兜底，不把风控页当正常结果。
 */

import { stripTags } from "./html.js";

const VIDEO_URL = "https://www.bilibili.com/video/";
const SUMMARY_MAX = 300;

function cleanText(raw) {
  return stripTags(String(raw ?? "").replace(/<\/?em[^>]*>/gi, ""));
}

/** 搜索 JSON → 视频条目（只存摘要，不存原文）。 */
export function parseBilibiliSearch(html) {
  let payload;
  try {
    payload = JSON.parse(String(html));
  } catch {
    return [];
  }
  if (!payload || payload.code !== 0) return [];
  const rows = payload.data && Array.isArray(payload.data.result) ? payload.data.result : [];
  const items = [];
  const seen = new Set();
  for (const row of rows) {
    if (!row) continue;
    const bvid = String(row.bvid || "");
    if (!bvid || seen.has(bvid)) continue;
    seen.add(bvid);
    const title = cleanText(row.title);
    if (!title) continue;
    const pubdate = Number(row.pubdate);
    const summary = cleanText(row.description).slice(0, SUMMARY_MAX) || null;
    items.push({
      title,
      source_url: `${VIDEO_URL}${bvid}`,
      summary,
      author: row.author ? String(row.author) : null,
      published_at:
        Number.isFinite(pubdate) && pubdate > 0 ? new Date(pubdate * 1000).toISOString() : null,
      source_name: "哔哩哔哩",
      bvid,
      aid: row.aid ?? null,
      play: row.play ?? null,
      danmaku: row.video_review ?? null,
      duration: row.duration ?? null,
      tag: row.tag ? cleanText(row.tag) : null,
    });
  }
  return items;
}
