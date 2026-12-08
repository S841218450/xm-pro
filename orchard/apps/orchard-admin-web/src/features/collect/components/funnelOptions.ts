import type { FunnelData, FunnelLayer } from "../mock";

/** 漏斗三层配色（深 → 浅绿） */
export const FUNNEL_GREENS = ["#00b42a", "#23c343", "#7cd88f"];

/** 层留存率（相对 L1），返回 "100" | "70.3" 形式的数字字符串。 */
export function retentionOf(layer: FunnelLayer, total: number): string {
  if (total <= 0) return "0";
  const rate = (layer.count / total) * 100;
  return rate.toFixed(rate >= 99 ? 0 : 1);
}

/** 层间流失文案：L1→L2 = 解析失败/规则过滤/去重；L2→L3 = 无效/低质量。 */
export function funnelDropText(data: FunnelData): Array<{ edge: string; parts: string[]; total: number }> {
  const edges: Array<{ edge: string; parts: string[]; total: number }> = [];
  const [l1, l2] = data.layers;
  if (l1 && l2) {
    const parts: string[] = [];
    if (l1.drop.parse) parts.push(`解析失败 ${l1.drop.parse}`);
    if (l1.drop.filtered) parts.push(`规则过滤 ${l1.drop.filtered}`);
    if (l1.drop.duplicated) parts.push(`去重 ${l1.drop.duplicated}`);
    edges.push({
      edge: "L1 → L2",
      parts,
      total: l1.drop.parse + l1.drop.filtered + l1.drop.duplicated,
    });
  }
  if (l2) {
    const invalid = l2.drop.filtered + l2.drop.parse + l2.drop.duplicated;
    edges.push({
      edge: "L2 → L3",
      parts: invalid ? [`无效内容/低质量 ${invalid}`] : [],
      total: invalid,
    });
  }
  return edges;
}

// 漏斗图形已改为 FunnelCard 内自绘 SVG（倒金字塔形状完全可控），不再走 ECharts
