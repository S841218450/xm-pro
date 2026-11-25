# xm-pro 开发规范 · 共用约定 v1.2

> 决策依据：`docs/decides/dev-spec-options.md`（40 项已确认：38 项按推荐 + 2 项由使用者指定：统一信封、ahooks useRequest）。
> 规范拆分为三份：共用（本文）｜[frontend.md](frontend.md)｜[backend.md](backend.md)。本文件是所有代码实现的前置约束；修改规范需更新版本号并同步 `AGENTS.md`。
> v1.2（2026-11-25）：原 development.md 拆分为 shared / frontend / backend 三份（决策 [0001](../decides/0001-dev-spec-split.md)）。
> v1.1（2026-11-20）：docs 重组为 `core/`（规范）+ `decides/`（决策）分管；CI 基线由 Jenkins 切换为 GitHub Actions；数据库基线切换为 PG 为主；部署细节移交 `docs/deploy.md`。

---

## 1. Monorepo 布局

```
xm-pro/
├── apps/
│   ├── web/              # Next.js 门户与工具前端
│   └── server/            # FastAPI 主服务
├── packages/
│   └── extractor/         # 无依赖页面抽取函数（插件与 browser-worker 共用，只写一份）
├── docs/                  # 开发规范、决策记录
├── extension/             # 浏览器插件（规划中）
└── infra/                 # docker-compose / Caddy / Jenkinsfile（实施时创建）
```

---

## 2. 命名规范

| 对象         | 规则                                                                                                           | 示例                       |
| ------------ | -------------------------------------------------------------------------------------------------------------- | -------------------------- |
| 前端组件文件 | PascalCase.tsx                                                                                                 | `PriceCard.tsx`            |
| 前端其余文件 | camelCase.ts，hooks 以 use 开头                                                                                | `usePriceList.ts`          |
| 样式文件     | 与组件同名 module.scss                                                                                         | `PriceCard.module.scss`    |
| SCSS 类名    | BEM：`block__element--modifier`，嵌套 ≤ 3 层                                                                   | `.price-card__tag--active` |
| Python       | PEP8：模块 snake_case、类 PascalCase、常量 UPPER_SNAKE、测试 `test_<模块>.py`                                  |                            |
| 数据库       | 库/表/列全 snake_case；表名**单数**、无前缀；布尔列 `is_xxx`；每表必有 `id`/`created_at`/`updated_at`；utf8mb4 | `price_item`               |
| API 路径     | `/api/<模块>/<资源复数>`，kebab-case，不加版本前缀                                                             | `/api/price/items`         |
| TS 枚举      | `as const` 对象 + 联合类型；**禁用 TS enum**                                                                   | 见下                       |
| TS 类型      | PascalCase，禁 `I` 前缀                                                                                        | `PriceItem`                |

```ts
// 枚举标准写法
const Platform = { JD: "jd", TaoBao: "taobao", PDD: "pdd" } as const;
type Platform = (typeof Platform)[keyof typeof Platform];
```

---

## 3. Git 规范

- **提交信息**：Conventional Commits，`type(scope): 中文描述`
  - type：`feat fix docs style refactor perf test build ci chore revert`
  - scope 取值：`web server extractor extension infra`
  - 示例：`feat(price): 商品价格列表接口`
- **分支**：短命功能分支 `feat/<主题>`（如 `feat/price-list`），PR 自合并；main 随时可部署
- **合并**：squash merge，main 保持线性
- **提交前**：lint + test 必须通过（pre-commit 钩子强制）
- **分类**：提交按变更性质拆分（feat/fix/docs 各自独立），禁止一大段混合变更
- **版本**：semver tag（v0.x 阶段）+ 手写 `CHANGELOG.md`（按版本列 feat/fix）

---

## 4. 环境与运行时

- **env**：`.env` gitignore + `.env.example` 提交；后端 pydantic-settings；前端仅非敏感值 `NEXT_PUBLIC_`；密钥只存服务器 .env / Jenkins credentials，永不进仓库
- **时间**：DB 存 UTC、API 传 ISO 8601、前端 dayjs 转本地展示（统一 dayjs，不引 date-fns）
- **状态边界**：请求态 = useRequest；客户端 UI 状态先 `useState`，跨组件树共享再加 Zustand
- **i18n**：仅中文，不引入 i18n 框架

---

## 5. CI/CD 与运维

> 细节正本：`docs/deploy.md`（compose/Caddy/Actions/部署脚本/备份恢复）。本节只保留原则。

- **门禁**：GitHub Actions lint（ruff + eslint）→ test（pytest，testcontainers 真 PG）→ build web；任一步失败终止，禁止合入 main
- **部署**：服务器本机构建镜像（`NODE_OPTIONS=--max-old-space-size=1024` 限内存），compose 编排 + Caddy 反代，部署脚本固定顺序执行
- **迁移**：新容器启动前执行 `alembic upgrade head`；迁移文件 autogenerate 后必须人工审查再提交
- **备份**：每日自动备份（PG pg_dump 为主）→ 本地 14 天 + 异机；每季度恢复演练
- **依赖更新**：关闭自动更新，手动月度批量升级 + 全量测试

---

## 6. 通用工具链

| 工具       | 配置要点                                                               |
| ---------- | ---------------------------------------------------------------------- |
| lefthook   | pre-commit：staged 文件跑 eslint/prettier/ruff；commit-msg：commitlint |
| commitlint | `@commitlint/config-conventional`，非法提交信息直接拒绝                |

---

## 7. 文档与协作

- 规范：`docs/core/`（shared / frontend / backend 三份）+ 根 `AGENTS.md`（AI 协作约束入口）；部署相关见 `docs/deploy.md`
- 决策记录：`docs/decides/` 目录，每条决策一个编号文件（背景/决定/理由/影响），与选项清单（`dev-spec-options.md`）同处一室
- IDE：提交 `.vscode/settings.json`（保存即格式化）+ `extensions.json`
- CHANGELOG：随版本 tag 手写更新
