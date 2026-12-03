// 政策资讯 mock（后端 decision.agri_info 落地后替换）
export type InfoType = "政策" | "资讯" | "预警";

export interface PolicyNewsItem {
  id: string;
  type: InfoType;
  title: string;
  summary: string;
  source: string;
  publishedAt: string;
  isRead: boolean;
}

export const policyNewsList: PolicyNewsItem[] = [
  {
    id: "n1",
    type: "政策",
    title: "新版《苹果园冬季管理技术规程》发布",
    summary:
      "规程更新了冬季清园、主干涂白与冻害预防的技术要求，明确早熟品种采后 15 日内完成基肥施用，新增了幼树防寒的操作细则。",
    source: "自治区农业农村厅",
    publishedAt: "2026-12-02",
    isRead: false,
  },
  {
    id: "n2",
    type: "资讯",
    title: "红富士产地价连续三日上行",
    summary:
      "烟台产区 80# 一二级货报价 4.82 元/斤，较上周上涨 7.6%；客商拿货积极性提高，冷库出货加快。建议关注在途订单定价窗口。",
    source: "惠农网产地行情",
    publishedAt: "2026-12-02",
    isRead: false,
  },
  {
    id: "n3",
    type: "预警",
    title: "未来一周昼夜温差增大 注意果园防冻",
    summary:
      "气象预报显示 12-05 至 12-08 有明显降温过程，最低气温接近 0°C，幼树与晚熟品种地块需提前做好防冻准备。",
    source: "广西气象台",
    publishedAt: "2026-12-01",
    isRead: true,
  },
  {
    id: "n4",
    type: "政策",
    title: "2027 年广西糖料蔗良法技术推广工作实施方案印发",
    summary:
      "实施方案明确脱毒健康种苗推广面积目标与补贴标准，农机作业补贴范围扩大到全程机械化环节。",
    source: "自治区农业农村厅",
    publishedAt: "2026-11-28",
    isRead: true,
  },
  {
    id: "n5",
    type: "资讯",
    title: "复合肥 45% 含量出厂价小幅回落",
    summary: "45% 含量氯基复合肥出厂价 2,850 元/吨，周环比下降 1.2%；经销商备货意愿一般。",
    source: "农资行情监测",
    publishedAt: "2026-11-27",
    isRead: true,
  },
];
