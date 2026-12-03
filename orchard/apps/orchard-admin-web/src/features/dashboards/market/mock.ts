// 行情看板 mock（后端 decision.goods_price_snapshot 聚合后替换）
export interface PriceMover {
  id: string;
  name: string;
  spec: string;
  price: number;
  changePct: number;
  spark: number[];
}

export interface MarketAlertItem {
  id: string;
  title: string;
  detail: string;
  level: "机会" | "风险";
}

export const gainers: PriceMover[] = [
  { id: "g1", name: "红富士 80#", spec: "烟台产地", price: 4.82, changePct: 7.6, spark: [4.48, 4.55, 4.61, 4.7, 4.66, 4.78, 4.82] },
  { id: "g2", name: "香蕉", spec: "南宁产地", price: 1.85, changePct: 3.9, spark: [1.78, 1.79, 1.8, 1.82, 1.81, 1.84, 1.85] },
  { id: "g3", name: "砂糖橘 55#", spec: "桂林产地", price: 3.12, changePct: 2.8, spark: [3.02, 3.04, 3.05, 3.08, 3.06, 3.1, 3.12] },
  { id: "g4", name: "白菜", spec: "南宁批发", price: 1.24, changePct: 2.4, spark: [1.2, 1.21, 1.2, 1.22, 1.23, 1.22, 1.24] },
  { id: "g5", name: "鸡蛋", spec: "南宁批发", price: 5.66, changePct: 1.8, spark: [5.54, 5.56, 5.55, 5.6, 5.58, 5.62, 5.66] },
];

export const losers: PriceMover[] = [
  { id: "l1", name: "复合肥 45%", spec: "出厂价", price: 2850, changePct: -1.2, spark: [2890, 2885, 2880, 2872, 2868, 2860, 2850] },
  { id: "l2", name: "白糖 现货", spec: "南宁", price: 5680, changePct: -0.9, spark: [5730, 5726, 5718, 5710, 5700, 5690, 5680] },
  { id: "l3", name: "豆油", spec: "批发", price: 61.4, changePct: -0.6, spark: [61.8, 61.7, 61.6, 61.55, 61.5, 61.45, 61.4] },
  { id: "l4", name: "草鱼", spec: "南宁批发", price: 7.8, changePct: -0.5, spark: [7.86, 7.85, 7.83, 7.82, 7.81, 7.82, 7.8] },
  { id: "l5", name: "吡虫啉 25%", spec: "农资", price: 96, changePct: -0.4, spark: [96.6, 96.4, 96.3, 96.2, 96.1, 96.1, 96] },
];

export const marketAlerts: MarketAlertItem[] = [
  {
    id: "m1",
    title: "红富士 30 日涨幅超 7%",
    detail: "产地价 4.82 元/斤接近近 60 日高点，关注定价窗口",
    level: "机会",
  },
  {
    id: "m2",
    title: "白糖现货跌破 5,700 元/吨",
    detail: "周环比 -0.9%，若有用糖需求可关注低位备货",
    level: "机会",
  },
  {
    id: "m3",
    title: "复合肥价格连续回落",
    detail: "45% 氯基 2,850 元/吨，12 月中旬前入库成本更低",
    level: "机会",
  },
  {
    id: "m4",
    title: "吡虫啉价格企稳",
    detail: "农资价格波动平稳，暂无集中采购必要",
    level: "风险",
  },
];
