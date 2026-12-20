import {
  defaultParamsOf,
  nextDraftKey,
  type SubTaskDraft,
} from "@/features/insight/collect-plans/planFormHelpers";
import type { CollectorOut } from "@/features/insight/collect-plans/types";

export const STEP_TITLES = ["采集目标", "采集器", "参数", "预览", "执行"];

export const TARGET_OPTIONS = [
  {
    value: "produce_price",
    label: "产地价格",
    desc: "产地/批发市场行情",
    codes: ["hui_nong", "mofcom_local"],
  },
  {
    value: "agri_input",
    label: "农资行情",
    desc: "化肥、农药与价格指数",
    codes: ["stats_agri_input", "moa_index", "fert_news"],
  },
  {
    value: "policy",
    label: "政策公告",
    desc: "部委与地方政务公开",
    codes: ["moa_gov", "gx_gov"],
  },
  {
    value: "news",
    label: "前沿资讯",
    desc: "农科院与行业媒体",
    codes: ["caas_news", "agri_info"],
  },
  {
    value: "weather",
    label: "气象预警",
    desc: "极端天气与预警",
    codes: ["weather_alarm"],
  },
  { value: "all", label: "全部采集器", desc: "不按业务目标筛选", codes: [] },
];

export const PRODUCE_PRODUCTS = [
  "砂糖橘",
  "沃柑",
  "香蕉",
  "火龙果",
  "芒果",
  "百香果",
  "荔枝",
  "龙眼",
  "柑橘",
  "甘蔗",
];

export const ORIGINS = [
  "广西",
  "南宁",
  "桂林",
  "柳州",
  "梧州",
  "北海",
  "钦州",
  "玉林",
  "百色",
  "贺州",
  "河池",
  "来宾",
  "崇左",
];

export const AGRI_CATEGORIES = ["化肥", "农药", "种子", "农膜", "饲料"];

export const AGRI_VARIETIES: Record<string, string[]> = {
  化肥: ["尿素", "复合肥", "磷肥", "钾肥", "有机肥"],
  农药: ["草甘膦", "草铵膦", "吡虫啉", "阿维菌素", "代森锰锌"],
  种子: ["水稻种", "玉米种", "蔬菜种"],
  农膜: ["地膜", "棚膜"],
  饲料: ["豆粕", "玉米", "鱼粉"],
};

export const POLICY_LEVELS = ["农业农村部", "广西", "南宁", "青秀区"];
export const POLICY_TOPICS = ["补贴", "产业", "环保", "土地", "乡村振兴", "质量安全"];

export const NEWS_DIRECTIONS = [
  "种植技术",
  "市场行情",
  "产业政策",
  "科研成果",
  "病虫害防治",
];

export const WEATHER_DISTRICTS = [
  "青秀区",
  "兴宁区",
  "江南区",
  "西乡塘区",
  "良庆区",
  "邕宁区",
  "武鸣区",
  "隆安县",
  "马山县",
  "上林县",
  "宾阳县",
  "横州市",
];

export const WEATHER_TYPES = ["暴雨", "高温", "干旱", "霜冻", "大风", "冰雹", "雷电", "寒潮"];

export interface TargetConfig {
  products: string[];
  origins: string[];
  agriCategory: string;
  agriVarieties: string[];
  agriRegions: string[];
  policyLevel: string;
  policyTopics: string[];
  newsDirections: string[];
  weatherDistricts: string[];
  weatherTypes: string[];
}

export const EMPTY_TARGET_CONFIG: TargetConfig = {
  products: [],
  origins: [],
  agriCategory: "",
  agriVarieties: [],
  agriRegions: [],
  policyLevel: "",
  policyTopics: [],
  newsDirections: [],
  weatherDistricts: [],
  weatherTypes: [],
};

/** 采集目标字段转公共关键词：只做去重，不在这里落库。 */
export function suggestedKeywords(target: string, config: TargetConfig): string[] {
  const values =
    target === "produce_price"
      ? [...config.products, ...config.origins]
      : target === "agri_input"
        ? [config.agriCategory, ...config.agriVarieties, ...config.agriRegions]
        : target === "policy"
          ? [config.policyLevel, ...config.policyTopics]
          : target === "news"
            ? config.newsDirections
            : target === "weather"
              ? [...config.weatherDistricts, ...config.weatherTypes]
              : [];
  return Array.from(new Set(values.map((item) => item.trim()).filter(Boolean)));
}

/** 校验目标字段是否足以生成采集方向。 */
export function validateTarget(target: string, config: TargetConfig): string | null {
  if (target === "produce_price") {
    if (config.products.length === 0) return "请选择要采集的农产品";
    if (config.origins.length === 0) return "请选择产地或地区";
  }
  if (target === "agri_input") {
    if (!config.agriCategory) return "请选择农资类型";
    if (config.agriVarieties.length === 0) return "请选择农资品种";
  }
  if (target === "policy" && !config.policyLevel) return "请选择政策层级或地区";
  if (target === "news" && config.newsDirections.length === 0) return "请选择资讯方向";
  if (target === "weather" && config.weatherDistricts.length === 0) return "请选择预警区县";
  return null;
}

/** 公共关键词与采集器追加关键词合并、去重。 */
export function mergeKeywords(common: string[], extra: string[]): string[] {
  return Array.from(
    new Set([...common, ...extra].map((keyword) => keyword.trim()).filter(Boolean)),
  );
}

export interface DraftSubtask extends SubTaskDraft {
  daily_item_cap: number;
}

/** 新建一个子任务草稿：字段默认全选，参数取采集器默认值。 */
export function createDraft(collector: CollectorOut): DraftSubtask {
  return {
    key: nextDraftKey(),
    collector_code: collector.code,
    keywords: [],
    params: defaultParamsOf(collector),
    fields: [...collector.available_fields],
    max_pages_per_keyword: 1,
    daily_item_cap: collector.pacing.daily_items > 0 ? collector.pacing.daily_items : 200,
  };
}
