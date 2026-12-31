/**
 * B 站 reply/main 评论主楼 JSON 解析（A2）。
 *
 * 响应：{code:0, data:{cursor:{is_end, all_count, pagination_reply:{next_offset}},
 *   replies:[{rpid, root, parent, rcount, like, ctime, member:{uname}, content:{message}, replies:[…]}]}}
 * 只取主楼评论（子评论由后续阶段补抓）；title 取首行压缩后的评论摘要，全文摘要截 300 字。
 */

function cleanText(raw) {
  return String(raw ?? "")
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function videoRef(pageUrl) {
  try {
    const params = new URL(pageUrl).searchParams;
    const oid = params.get("oid");
    if (oid) return `av${oid}`;
    const bvid = params.get("bvid");
    if (bvid) return bvid;
  } catch {
    // pageUrl 异常时退回通用地址
  }
  return "";
}

/** 评论主楼 JSON → 条目（rpid 做 source_url 区分，指纹天然唯一）。 */
export function parseBilibiliReply(html, pageUrl) {
  let payload;
  try {
    payload = JSON.parse(String(html));
  } catch {
    return [];
  }
  if (!payload || payload.code !== 0) return [];
  const rows = payload.data && Array.isArray(payload.data.replies) ? payload.data.replies : [];
  const ref = videoRef(pageUrl);
  const items = [];
  const seen = new Set();
  const pushRow = (row) => {
    if (!row || row.rpid == null) return;
    const rpid = String(row.rpid);
    if (seen.has(rpid)) return;
    const message = cleanText((row.content || {}).message);
    if (!message) return;
    seen.add(rpid);
    const ctime = Number(row.ctime);
    items.push({
      title: message.slice(0, 80),
      source_url: `https://www.bilibili.com/video/${ref}?comment_id=${rpid}`,
      summary: message.slice(0, 300),
      author: row.member && row.member.uname ? String(row.member.uname) : null,
      published_at:
        Number.isFinite(ctime) && ctime > 0 ? new Date(ctime * 1000).toISOString() : null,
      source_name: "哔哩哔哩",
      dedupe_key: `bilibili:comment:${rpid}`,
      rpid,
      root: row.root != null ? String(row.root) : null,
      like: row.like ?? null,
      rcount: row.rcount ?? null,
    });
  };
  for (const row of rows) {
    pushRow(row);
    // 主楼内嵌的子评论（内嵌条数不足 rcount 时由采集器再翻子楼接口补抓）
    if (row && Array.isArray(row.replies)) {
      for (const child of row.replies) pushRow(child);
    }
  }
  return items;
}
