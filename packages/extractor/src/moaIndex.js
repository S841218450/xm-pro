/**
 * 农业农村部「农产品批发价格 200 指数」解析（日频 JSON，2026-12 实测）。
 *
 * 接口返回三个等长平行数组：
 *   [
 *     ["2026年12月11日", …],              // 日期
 *     ["农产品批发价格200指数", …],        // 指标名
 *     ["114.81", …]                       // 数值（指数点位）
 *   ]
 * 同一指标在数组里可能出现多次（不同日期），按原样逐条产出。
 */

/** "2026年12月11日" → ISO；解析失败返回 null。 */
export function parseChineseDate(text) {
  const m = String(text || "").match(/(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日/);
  if (!m) return null;
  const d = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])));
  return Number.isNaN(d.getTime()) ? null : d.toISOString();
}

export function parseMoa200zs(html, pageUrl) {
  let payload;
  try {
    payload = JSON.parse(html);
  } catch {
    return []; // 非 JSON（被拦或改版）→ 0 条，由 pipeline 记空页并走熔断
  }
  if (!Array.isArray(payload) || payload.length < 3) return [];
  const [dates, names, values] = payload;
  if (!Array.isArray(dates) || !Array.isArray(names) || !Array.isArray(values)) return [];

  const items = [];
  const total = Math.min(dates.length, names.length, values.length);
  for (let i = 0; i < total; i += 1) {
    const name = String(names[i] || "").trim();
    const sampleAt = parseChineseDate(dates[i]);
    const value = Number(values[i]);
    if (!name || !sampleAt || !Number.isFinite(value)) continue;
    items.push({
      title: `${name} ${dates[i]}`,
      source_url: pageUrl,
      published_at: sampleAt,
      source_name: "农业农村部",
      summary: null,
      region: "全国",
      variety: name.replace(/指数$/, ""),
      category: "index",
      price: value,
      unit: "点",
    });
  }
  return items;
}
