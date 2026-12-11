/** 解析器注册表：parser_key → 纯函数 (html, pageUrl) => items[]。 */

import { parseGovList } from "./govTrs.js";
import { parseHuiNongList } from "./huiNong.js";

export const PARSERS = {
  gov_trs: parseGovList,
  hui_nong_list: parseHuiNongList,
};

export function getParser(key) {
  return PARSERS[key] ?? null;
}
