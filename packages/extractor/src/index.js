/** 解析器注册表：parser_key → 纯函数 (html, pageUrl) => items[]。 */

import { parseBilibiliSearch } from "./bilibili.js";
import { parseBilibiliReply } from "./bilibiliReply.js";
import { parseFertList } from "./fert.js";
import { parseGovList } from "./govTrs.js";
import { parseHuiNongList } from "./huiNong.js";
import { parseJdDetail } from "./jdDetail.js";
import { parseMoa200zs } from "./moaIndex.js";
import { parseMofcomLocalArticle, parseMofcomLocalList } from "./mofcom.js";
import { parseAgriList, parseCaasList, parseMoaList } from "./news.js";
import { parseStatsAgriTable, parseStatsList } from "./stats.js";
import { parseWeatherAlarm } from "./weather.js";

export const PARSERS = {
  bilibili_search: parseBilibiliSearch,
  bilibili_reply: parseBilibiliReply,
  gov_trs: parseGovList,
  hui_nong_list: parseHuiNongList,
  jd_detail: parseJdDetail,
  stats_list: parseStatsList,
  stats_agri_table: parseStatsAgriTable,
  moa_200zs: parseMoa200zs,
  mofcom_local_list: parseMofcomLocalList,
  mofcom_local_article: parseMofcomLocalArticle,
  moa_list: parseMoaList,
  agri_list: parseAgriList,
  caas_list: parseCaasList,
  fert_list: parseFertList,
  weather_alarm: parseWeatherAlarm,
};

export function getParser(key) {
  return PARSERS[key] ?? null;
}
