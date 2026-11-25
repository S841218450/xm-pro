# 0001 · 开发规范文档拆分为共用/前端/后端三份

- 状态：accepted
- 日期：2026-11-25

## 背景

规范正文 `docs/core/development.md` 单文件承载共用、前端、后端三类约定，查阅任一端规范都要穿过无关章节；且规范会随工具模块增多持续增长（此前讨论约定超过 400~500 行或模块规范占大头时拆分）。本次讨论中使用者明确选择现在拆分。

## 决定

将 `docs/core/development.md` 拆分为同目录三份：

- `shared.md`：Monorepo 布局、命名、Git、环境与运行时、CI/CD 原则、通用工具链、文档与协作
- `frontend.md`：前端目录结构、组件规范、前端工具链
- `backend.md`：后端目录结构、接口规范与错误码附录、后端工具链

规范版本号升为 v1.2；`AGENTS.md` 保持唯一入口不变，链接更新为三份文件；原 `development.md` 删除。

## 理由

- 前后端规范各自内聚，阅读与引用不再穿过无关段落。
- AGENTS.md 摘要入口性质不变，AI 协作约束仍单点生效，不受拆分影响。
- 代价：跨端约定（命名表、统一信封契约）需明确归属并互相链接，存在断链风险；靠 AGENTS.md 入口 + 文内互链兜底。
- 当前正文仅 187 行，本可暂缓；使用者权衡后选择现在拆，避免后续边增长边拆的双重迁移成本。

## 影响

- `AGENTS.md` 开头规范链接与硬性规则 8 的"附录 A"指向改为 `backend.md`。
- `README.md`、`docs/deploy.md`、`apps/web/AGENTS.md` 中对 `development.md` 的活引用同步更新；`docs/decides/dev-spec-options.md`、`CHANGELOG.md` 为历史记录不改。
- 后续新增规范内容先判断归属（共用/前端/后端）再落入对应文件。
- `docs/decides/README.md` 现有文件表登记本决策。
