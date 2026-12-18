# AGENTS.md

xm-pro 个人自用工具平台（monorepo：portal + server + extractor）。AI 协作与人工开发共同遵守的规范入口。

- 领域规范：[docs/规范/](docs/规范/)（工程规范 / 前端规范 / 接口规范，冲突时以它为准）
- 项目架构：[docs/架构/项目架构.md](docs/架构/项目架构.md)（运行拓扑 / 模块边界 / 数据模型 / 容量预算）
- 决策归档：[docs/decisions/](docs/decisions/)（重大决策定稿后先归档再执行）

## 技术栈

- 前端：React 19 + Next.js 16.4(App Router) + TypeScript strict + Arco Design 2.66 + lucide-react + ahooks + ECharts + SCSS Modules（禁 Tailwind）
- 后端：FastAPI + uv + SQLAlchemy 2 async + Alembic + APScheduler + loguru
- 数据与运行时：PostgreSQL（**已定**，复用主机实例）+ pgvector、Redis（缓存/会话/冷却）+ PG 表即队列（`job_run`）、独立 scheduler / worker / agent-worker / browser-worker、1Panel nginx + Docker Compose → [技术选型补充](docs/decisions/2026-11-27-技术选型补充-数据库队列与Agent运行时.md)、[部署口径统一](orchard/docs/决策/2026-12-10-部署口径统一-复用共享数据层与1Panel边缘.md)；数据库落地细则见 [docs/规范/数据库规范.md](docs/规范/数据库规范.md)
- 包管理：pnpm workspaces（JS）/ uv（Python）；Node ≥ 22 / Python 3.12

## 目录结构与当前进度

```
xm-pro/
├── apps/portal/        # Next.js 前端（features 模式）—— 待初始化
├── orchard/apps/api/   # FastAPI 后端（modules 模式）—— 已在用，后端统一落此处
├── packages/extractor/ # 无依赖抽取函数 —— 待初始化
├── docs/               # 规范 + 架构 + 决策记录 —— 已有
├── extension/          # 浏览器插件 —— 规划中，勿提前创建
└── orchard/infra/      # 整体编排 compose + 1Panel nginx 片段（后端服务级 compose 在 orchard/apps/api/deploy/）
```

> 2026-12-10：原 `apps/server` B0 骨架（2026-12-08 初始化）经确认属搭建位置错误，worker/scheduler 与 redis/apscheduler 依赖已并入 `orchard/apps/api`（arq 已随后续 PG 队列决策移除），骨架目录已删除；CI 的 xmpro-server job 同步移除。后端设计、开发与验证一律基于 `orchard/apps/api`（细则见 orchard/apps/api/AGENTS.md）。**前端已存在，勿重建**：orchard/apps/orchard-admin-web；xm-pro 前端批次另行处理。部署形态以 [docs/决策/2026-12-10-部署口径统一](orchard/docs/决策/2026-12-10-部署口径统一-复用共享数据层与1Panel边缘.md) 为准（B0 的 compose/18000 口径已被其取代）。
> 注意：`modules/` 业务模块、`lib/request.ts`、`features/` 等按规范属"业务落地时创建"，骨架阶段不存在，不要凭空引用。

## 环境与常用命令

```bash
# 后端（orchard/api；细则见 orchard/apps/api/AGENTS.md）
uv sync --directory orchard/apps/api
uv run --directory orchard/apps/api pytest

# PC 前端（细则见 orchard/apps/orchard-admin-web/AGENTS.md）
pnpm install

# 提交钩子（commit-msg 中文类型+emoji 校验 / pre-commit ruff+oxlint）
# lefthook 可执行文件未装时：从 npmmirror 下载 lefthook-darwin-x64 二进制放 ~/.local/bin，
# 然后 lefthook install（lefthook.yml 在仓库根）
```

## 硬性规则（违反即返工）

> 以下为红线摘要；**正文唯一事实源在 [docs/规范/](docs/规范/)**，本清单与规范冲突时以规范为准，修改规范后同步本清单。

1. **统一信封**：所有业务接口返回 `{success, code, data, msg}`；业务错误 HTTP 200 + code 1001+；仅 `/api/health`、`/api/health/ready` 豁免。路由必须标 `response_model=Envelope[XxxOut]`。→ [接口规范 §1/§2](docs/规范/接口规范.md)
2. **use client**：凡 import Arco 组件或反馈 API 的页面/组件一律 `"use client"`；根 `app/layout.tsx` 保持 Server Component，用 `ArcoProvider` 包 children。Arco 组件无内置 `"use client"`，不得在 RSC 直接引用。→ [前端规范 §3](docs/规范/前端规范.md)
3. **请求**：只经 `lib/request.ts`（解包信封/抛 BizError/401 跳登录）；hooks 用 ahooks `useRequest`，禁止手写 loading state；TanStack Query 已移除勿引入。→ [前端规范 §4/§5](docs/规范/前端规范.md)
4. **Arco 红线**：反馈经 `useArcoFeedback()`（message/notification/modal），禁用静态 `Message.xxx`/`Modal.confirm`；`ArcoProvider` 是唯一引入 `arco.css`、`react-19-adapter` 和 holder 的地方；主题只改 ConfigProvider theme/CSS 变量，禁止 SCSS 覆盖 `.arco-*` 内部类名。→ [前端规范 §3/§6](docs/规范/前端规范.md)
5. **抽取逻辑只写一份**：页面解析只能写在 `packages/extractor/`（无依赖纯 JS），Python 侧经 evaluate 复用，禁止重写。→ [工程规范 §1.1](docs/规范/工程规范.md)
6. **命名**：组件 PascalCase.tsx；其余 camelCase；SCSS 用 BEM ≤ 3 层嵌套；DB 表名单数 snake_case；API 资源复数 kebab-case；TS 禁 enum（用 as const）。→ [工程规范 §2](docs/规范/工程规范.md)
7. **提交**：中文类型 + emoji 修饰、范围细分与分点提交纪律，见 → [工程规范 §3](docs/规范/工程规范.md)。
8. **错误码**：新模块先在 [接口规范附录](docs/规范/接口规范.md) 申请 100 段位再使用。
9. **密钥**：永不进仓库（.env gitignore，example 提交）。→ [工程规范 §5](docs/规范/工程规范.md)
10. **迁移**：alembic autogenerate 后必须人工审查再提交。→ [工程规范 §6](docs/规范/工程规范.md)（该节 CI/备份为旧口径，勿据此新建实现）
11. **图标**：应用图标仅用 `lucide-react`（16/20）；业务代码不 import `@arco-design/web-react/icon`，Arco 组件内部自带图标除外。→ [前端规范 §6.7](docs/规范/前端规范.md)
12. **后端结构与文件边界**：模块优先（禁止全局 `services/`、`repositories/`）；同一功能多个文件必须用目录收集，只有确实单文件才允许 `service.py` 平铺；**单文件 > 1500 行 CI 直接失败**，模块层文件超上限（service/repo/router 200 行、schemas/models 400 行）必须拆目录。→ [后端规范 §2/§4](docs/规范/后端规范.md)
13. **CRUD 与返回体**：列表必须分页且**不得内嵌明细**；状态轮询只返回状态，基础数据走详情接口；禁止全量查询、禁止冗余字段、禁止 `XxxIn` 带服务端字段、禁止 `select("*")` 与拼 SQL。→ [接口规范 §3/§5](docs/规范/接口规范.md)、[数据库规范 §5](docs/规范/数据库规范.md)
14. **守门即契约**：规范里每条硬约束都有规则 ID（`LAYOUT-*`/`API-*`/`DB-*`/`BASIC-*`/`FE-*`/`COMMENT-*`/`DOC-*`），由 `scripts/guards/check_conventions.py` 机器校验；改规范必须同批改脚本与自测，**禁止只在文档里加约束**。豁免只能写 `# guard: allow-<规则ID> <理由>`（报告可审计）。
15. **流程图**：文档涉及业务流程（存在含「流程/闭环/链路/时序」的标题）时必须内嵌流程执行图——mermaid（`flowchart`/`sequenceDiagram`）或文本流程图（text 围栏代码块含 `→ ↓ ├ └` 连接符）均可；守门规则 `DOC-001`，md 豁免在文档头 10 行写 `<!-- guard: allow-DOC-001 理由 -->`。→ [工程规范 §7](docs/规范/工程规范.md)
16. **注释**：函数/类 docstring ≤3 行、字段备注 ≤1 行、注释不写变更日期（历史只进 `docs/decisions/`），改代码时直接改写原注释语义；模块头可写契约但同样禁变更日志。→ [工程规范 §8](docs/规范/工程规范.md)
17. **禁止 N+1**：`for` 循环内不得逐条执行 `session` 查询；能批量 `IN`/join/`UPDATE` 就批量，或把查询移到循环外。守门规则 `DB-009`。→ [数据库规范 §5.4](docs/规范/数据库规范.md)

## 其他约束（真实项目常见坑位）

- **依赖纪律**：不随意新增 npm/pip 依赖；确需引入先说明理由并确认与现有栈不冲突（如日期只 dayjs、状态共享先 useState 后 Zustand）。
- **时间**：DB 存 UTC、API 传 ISO 8601、前端 dayjs 转本地展示。
- **分层**：router 薄、service 厚；app/ 路由壳只做组装，业务进 features/。后端逐层职责与文件边界见 [后端规范](docs/规范/后端规范.md)。
- **Next.js 16.4 版本较新**：初始化 `apps/portal` 后写前端代码前先看其 `AGENTS.md` 提示（当前主链前端未初始化，本条暂不适用），必要时查阅 `node_modules/next/dist/docs/`；注意 `next lint` 已移除、`params/searchParams/cookies/headers` 异步、Turbopack 默认，勿凭记忆套用旧版 API。
- **不改无关代码**：只做被要求的改动；不加注释/文档/兼容层除非必要。

## 完成前验证清单

改动后必须逐项通过再收工（只列当前存在的端；主链初始化后补充）：

1. `orchard/apps/api`（动了后端）：`uv run pytest` / `uv run ruff check .` / `uv run mypy app`
2. `orchard/apps/api`（改了模型或迁移）：`uv run alembic check`（检测模型与迁移 drift；需本地库已启动）
3. `orchard/apps/orchard-admin-web`（动了前端）：`pnpm --filter orchard-admin-web lint` + `pnpm --filter orchard-admin-web build`
4. 规范红线自查：`python3 scripts/guards/check_conventions.py --strict`（0 违规 0 预警；CI 也会跑）
5. 守门脚本自测：`python3 scripts/guards/tests/test_rules.py`（每条规则「坏样本必报 / 好样本必过」，脚本改动后必跑）
6. 验收结论按 [测试规范](docs/规范/测试规范.md)：只认脚本退出码与断言输出，留痕 `.temp/`，禁止主观判断

## 提交

提交格式、类型词表、emoji 映射、范围词表与分点提交纪律的唯一事实源在 [工程规范 §3](docs/规范/工程规范.md)；此处不重复维护。要点：中文类型（禁 feat/fix）+ emoji 修饰、范围按需细分、区分类型分点提交、main 随时可部署。

## 文档索引

| 文档 | 内容 |
| ---- | ---- |
| [docs/规范/工程规范.md](docs/规范/工程规范.md) | 结构/命名/Git/工具链/环境/CI/注释/协作 |
| [docs/规范/前端规范.md](docs/规范/前端规范.md) | 前端目录/组件/请求层/Arco 红线/Next 16 注意事项 |
| [docs/规范/接口规范.md](docs/规范/接口规范.md) | 统一信封/错误码/分页/Schema |
| [docs/规范/数据库规范.md](docs/规范/数据库规范.md) | PostgreSQL/扩展/命名/事务/索引/Redis/备份/迁移纪律 |
| [docs/规范/后端规范.md](docs/规范/后端规范.md) | 后端分层/文件职责/目录收集/行数硬线/CRUD 标准/守门规则 ID |
| [docs/规范/测试规范.md](docs/规范/测试规范.md) | 验收三件套/scripts 分类/验收纪律（只认脚本退出码）/.temp 缓存目录 |
| [docs/规范/前端技能参考/generic/](docs/规范/前端技能参考/generic) | 技术无关的前端通用习惯（分层/编码/样式/工程配置） |
| [docs/架构/项目架构.md](docs/架构/项目架构.md) | 运行拓扑/模块/数据模型/容量预算/实施批次 |
| [docs/decisions/2026-11-27-前端组件库切换-ArcoDesign与Next16.md](docs/decisions/2026-11-27-前端组件库切换-ArcoDesign与Next16.md) | Arco/Next 16 版本、客户端边界、React 19 adapter |
| [docs/decisions/](docs/decisions/) | 决策归档（技术选型 40 项定版、数据库/队列/Agent 运行时补充） |
| apps/portal/AGENTS.md | Next.js 版本差异提示（`next dev` 自动生成，初始化后才有） |

> AI生成
