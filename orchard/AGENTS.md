# orchard AGENTS（跨端共享约束入口）

果园项目共享约束。**各端细则在各自目录的 AGENTS.md**（`apps/api`、`apps/orchard-admin-web`、`apps/h5`），编辑哪端加载哪端；端内文件与本文件冲突时以端内为准。与根目录 xm-pro 通用规范冲突时，以本项目为准。

## 结构与技术栈

| 目录 | 端 | 技术栈 | 细则约束 |
| --- | --- | --- | --- |
| `apps/api` | 后端 | FastAPI + Python 3.12 + SQLAlchemy 2 async + PostgreSQL 17 + Redis 7 + ARQ + APScheduler | [apps/api/AGENTS.md](apps/api/AGENTS.md) |
| `apps/orchard-admin-web` | PC 后台 | React 19 + Vite + TS + Arco Design 2.66 + ECharts | [apps/orchard-admin-web/AGENTS.md](apps/orchard-admin-web/AGENTS.md) |
| `apps/h5` | H5 前台 | React 19 + Vite + TS + antd-mobile 5.43 | [apps/h5/AGENTS.md](apps/h5/AGENTS.md) |
| `packages/shared` | 共享 | OpenAPI 类型/请求封装（待建） | — |

## 全局红线（跨端契约，违反即返工）

1. **密钥**：密钥/OSS 私钥/支付证书永不进仓库（`.env` gitignore，`.env.example` 提交占位）。
2. **数据契约**：金额/重量 `Decimal` + `NUMERIC(12,2)`/`NUMERIC(12,3)`，全链路禁 float；时间存 UTC、传 ISO 8601、前端 dayjs 展示。
3. **主键**：模块前缀雪花 id（`String(32)`，形如 "1003"+18 位核心），不用自增/UUID；新实体先在 `SnowflakeModule` 注册。
4. **统一信封**：`{success, code, data, msg}`，仅 `/api/health` 豁免；分页 `{list, total, page, page_size}`。
5. **图标**：PC/H5 应用图标只用 `lucide-react`（16/20）。
6. **文档**：新增模块先更新 `docs/架构/系统架构.md` 与 `docs/需求/功能清单.md`；重要技术决策落 `docs/决策/`（`YYYY-MM-DD-主题.md`）；文档与代码不一致时以代码为准并回改文档。
7. **范围**：首版不做 IoT、多租户 SaaS、复杂成本分摊；先 M0–M3 闭环再扩展。
8. **提交**：`emoji 类型(范围): 中文描述`——类型用中文词表并加 emoji 修饰：功能 ✨ / 修复 🐛 / 文档 📝 / 重构 ♻️ / 格式 🎨 / 测试 ✅ / 性能 ⚡ / 构建 📦 / 配置 🔧 / 依赖 ⬆️ / 清理 🗑️ / 维护 🛠️ / 合并 🔀；禁 feat/fix 等英文类型。范围在 orchard 内细分：`api / admin-web / h5 / shared / infra / docs`（仓库级改动仍用 `(orchard)`）。**分点提交**：一个提交只做一件事，同批改动按类型与模块拆成多个小提交依次提交，禁止大模块一次提交、禁止多类型合并提交。

## 常用命令

见各端 AGENTS.md（后端在 `apps/api`，前端在 `apps/orchard-admin-web`）。
