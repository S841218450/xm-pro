/**
 * 气象灾害预警解析（中央气象台/中国天气网全量预警 JSON，2026-12 实测）。
 *
 * `http://product.weather.com.cn/alarm/grepalarm_cn.php?_=<ts>` 返回：
 *   var alarminfo={"count":"848","data":[
 *     ["广西壮族自治区桂林市全州县","101300508-20261214085100-0501.html","111.07","25.93",
 *      "45032441600000_20261214085132","45032441600000_20261214085132",
 *      "广西壮族自治区桂林市全州县发布大风蓝色预警信号"], …]}
 *
 * 一次抓全国（约 850 条），区县白名单在子任务关键词里配（如 青秀区/兴宾区），
 * 未命中的条目由 pipeline 记为 keyword_miss，不会入基底表。
 * 详情页形如 `https://www.weather.com.cn/alarm/newalarmcontent.shtml?file=<第2列>`。
 */

export const ALARM_DETAIL_BASE = "https://www.weather.com.cn/alarm/newalarmcontent.shtml?file=";

export function parseWeatherAlarm(html, pageUrl) {
  let payload;
  try {
    const raw = String(html);
    payload = JSON.parse(raw.slice(raw.indexOf("{")).replace(/;\s*$/, ""));
  } catch {
    return [];
  }
  const rows = payload && Array.isArray(payload.data) ? payload.data : [];
  const items = [];
  const seen = new Set();
  for (const row of rows) {
    if (!Array.isArray(row) || row.length < 7) continue;
    const [area, file] = row;
    const title = String(row[6] || "").trim();
    if (!title || !file) continue;
    const detailUrl = `${ALARM_DETAIL_BASE}${file}`;
    if (seen.has(detailUrl)) continue;
    seen.add(detailUrl);
    const parsed = parseAlarmTitle(title);
    items.push({
      title,
      source_url: detailUrl,
      published_at: parseAlertTime(row[4]),
      source_name: "中国天气网",
      summary: null,
      region: stripProvince(String(area)),
      alarm_type: parsed.type,
      level: parsed.level,
      detail_url: detailUrl,
    });
  }
  return items;
}

/** 「…发布大风蓝色预警信号」→ {type:"大风", level:"蓝色"}；解析不出就留空不猜。 */
function parseAlarmTitle(title) {
  const m = title.match(/发布(.+?)(蓝色|黄色|橙色|红色)预警/);
  return m ? { type: m[1].trim(), level: m[2] } : { type: "", level: "" };
}

/**
 * 「广西壮族自治区桂林市全州县」→「桂林市全州县」（去掉省级前缀）。
 * 不做「猜最后一级」的裁剪：全州县本身含「州」，任何字符白名单都会误伤；
 * 保留「市+区县」两级既够区分，也能直接对应区县白名单关键词。
 */
function stripProvince(area) {
  const text = String(area || "");
  const stripped = text.replace(/^[\u4e00-\u9fa5]{2,10}?(?:省|自治区)/, "");
  return stripped || text;
}

/** alertid 尾段是发布时间 `20261214085132`（北京时间），转成 UTC ISO。 */
function parseAlertTime(alertId) {
  const m = String(alertId || "").match(/_(\d{14})$/);
  if (!m) return null;
  const s = m[1];
  const iso = `${s.slice(0, 4)}-${s.slice(4, 6)}-${s.slice(6, 8)}T${s.slice(8, 10)}:${s.slice(
    10,
    12,
  )}:${s.slice(12, 14)}+08:00`;
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? null : d.toISOString();
}
