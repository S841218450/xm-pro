/**
 * 京东商品详情解析（B3 适配器；选择器来自 voc 实测：.sku-name / #name h1 /
 * .summary-price .p-price / #jd-price / J-p-<sku>）。只取商品名、价格、规格摘要；
 * 不存原文。花括号里的 fixture 为合成样本（真实登录态页面实测留 B0）。
 */

import { stripTags } from "./html.js";

function chunkAfter(html, marker) {
  const m = marker.exec(html);
  if (!m) return "";
  const gt = html.indexOf(">", m.index + m[0].length);
  if (gt < 0) return "";
  return stripTags(html.slice(gt + 1, gt + 500));
}

function pickPrice(html) {
  const markers = [
    /class="[^"]*J-p-\d+[^"]*"/i,
    /id=["']jd-price["']/i,
    /class="[^"]*p-price[^"]*"/i,
  ];
  for (const marker of markers) {
    const text = chunkAfter(html, marker).replace(/,/g, "");
    const m = text.match(/\d+(?:\.\d+)?/);
    if (m) return m[0];
  }
  return null;
}

function pickSpec(html) {
  const m = /<div[^>]*id=["']p-parameter["'][^>]*>/i.exec(html);
  if (!m) return null;
  const text = stripTags(html.slice(m.index, m.index + 1200));
  return text ? text.slice(0, 200) : null;
}

export function parseJdDetail(html, pageUrl) {
  const source = String(html ?? "");
  const titleEl =
    /<div[^>]*class="[^"]*sku-name[^"]*"[^>]*>([\s\S]*?)<\/div>/i.exec(source) ||
    /<h1[^>]*>([\s\S]*?)<\/h1>/i.exec(source);
  const goodsName = titleEl ? stripTags(titleEl[1]) : "";
  const price = pickPrice(source);
  if (!goodsName || !price) return [];
  const sampleAt = new Date().toISOString();
  return [
    {
      title: goodsName,
      source_url: pageUrl,
      published_at: sampleAt,
      summary: null,
      source_name: "京东",
      goods_name: goodsName,
      spec: pickSpec(source),
      price,
      sample_at: sampleAt,
      region: "京东",
      variety: goodsName.slice(0, 64),
      unit: "元/件",
      dedupe_key: `jd_detail:${pageUrl}`,
    },
  ];
}
