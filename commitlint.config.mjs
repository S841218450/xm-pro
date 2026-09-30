/**
 * @type {import('@commitlint/types').UserConfig}
 * 提交格式：type(scope): 中文描述 —— 见 docs/development.md 第 3 章
 */
export default {
  extends: ["@commitlint/config-conventional"],
  rules: {
    "scope-enum": [2, "always", ["portal", "server", "extractor", "extension", "infra", "repo"]],
    "subject-case": [0], // 中文描述不受英文 case 规则约束
    "header-max-length": [2, "always", 100],
  },
};
