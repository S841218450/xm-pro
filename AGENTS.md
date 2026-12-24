# AGENTS.md

xm-pro 个人自用工具平台（monorepo：portal + server + extractor）。AI 协作与人工开发共同遵守的规范入口。

- 领域规范：[docs/规范/](docs/规范/)（工程规范 / 前端规范 / 接口规范，冲突时以它为准）
- 项目架构：[docs/架构/项目架构.md](docs/架构/项目架构.md)（运行拓扑 / 模块边界 / 数据模型 / 容量预算）
- 决策归档：[docs/decisions/](docs/decisions/)（平台级）与 [orchard/docs/决策/](orchard/docs/决策/)（orchard 业务级），重大决策定稿后先归档再执行
- 方案流程：[docs/规范/方案与执行流程.md](docs/规范/方案与执行流程.md)（触发硬清单 / 五节模板 / 五态流转 / 分阶段执行）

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

## 红线索引（只做路径映射，不复述正文）

> 规则正文唯一事实源在 [docs/规范/](docs/规范/)，本文件与规范冲突时以规范为准；**改规则只改规范文件，不同步本清单**。硬约束由 `scripts/guards/check_conventions.py` 机器校验（规则 ID、豁免写法见 [工程规范 §4](docs/规范/工程规范.md)）。

| 红线主题 | 唯一事实源 |
| ---- | ---- |
| 统一信封 / 业务错误码分工 | [接口规范 §1/§2](docs/规范/接口规范.md) |
| use client / ArcoProvider 客户端边界 | [前端规范 §3](docs/规范/前端规范.md) |
| 请求只经 lib/request.ts / ahooks useRequest | [前端规范 §4/§5](docs/规范/前端规范.md) |
| Arco 使用红线（反馈 / 主题 / 图标） | [前端规范 §6](docs/规范/前端规范.md) |
| 抽取逻辑只写一份（packages/extractor） | [工程规范 §1.1](docs/规范/工程规范.md) |
| 命名（组件 / DB / API / TS 禁 enum） | [工程规范 §2](docs/规范/工程规范.md)、[接口规范 §4](docs/规范/接口规范.md)、[数据库规范 §2](docs/规范/数据库规范.md) |
| 提交格式（中文类型 + emoji + 分点） | [工程规范 §3](docs/规范/工程规范.md) |
| 错误码段位先申请再使用 | [接口规范 §7](docs/规范/接口规范.md) |
| 密钥与 env 管理 | [工程规范 §5](docs/规范/工程规范.md) |
| 迁移纪律（autogenerate 人工审查） | [数据库规范 §8](docs/规范/数据库规范.md) |
| 后端结构与文件边界（1500 行硬线） | [后端规范 §2/§4](docs/规范/后端规范.md) |
| CRUD 与返回体（分页 / 禁内嵌明细 / 禁 select("*")） | [接口规范 §3/§5](docs/规范/接口规范.md)、[数据库规范 §5](docs/规范/数据库规范.md) |
| 流程图规则（DOC-001） | [工程规范 §7](docs/规范/工程规范.md) |
| 注释规范（docstring / 禁变更日志） | [工程规范 §8](docs/规范/工程规范.md) |
| 禁 N+1（DB-009） | [数据库规范 §5.5/§9](docs/规范/数据库规范.md) |

## 其他约束（只做路径映射，未入规范的保留原文）

- **依赖纪律**：不随意新增 npm/pip 依赖；确需引入先说明理由并确认与现有栈不冲突。→ [工程规范 §5](docs/规范/工程规范.md)
- **时间**：DB 存 UTC、API 传 ISO 8601、前端 dayjs 转本地展示。→ [工程规范 §5](docs/规范/工程规范.md)
- **分层**：router 薄、service 厚；app/ 路由壳只做组装，业务进 features/。→ [后端规范 §3](docs/规范/后端规范.md)、[前端规范 §1](docs/规范/前端规范.md)
- **Next.js 16.4 版本较新**：写前端前先看 [前端规范 §8](docs/规范/前端规范.md) 与其 `AGENTS.md` 提示。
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
| [docs/规范/方案与执行流程.md](docs/规范/方案与执行流程.md) | 决策归档双目录口径/触发硬清单/方案五节模板/五态流转/分阶段执行 |
| [docs/架构/项目架构.md](docs/架构/项目架构.md) | 运行拓扑/模块/数据模型/容量预算/实施批次 |
| [docs/decisions/2026-11-27-前端组件库切换-ArcoDesign与Next16.md](docs/decisions/2026-11-27-前端组件库切换-ArcoDesign与Next16.md) | Arco/Next 16 版本、客户端边界、React 19 adapter |
| [docs/decisions/](docs/decisions/) | 决策归档（技术选型 40 项定版、数据库/队列/Agent 运行时补充） |
| apps/portal/AGENTS.md | Next.js 版本差异提示（`next dev` 自动生成，初始化后才有） |

> AI生成
