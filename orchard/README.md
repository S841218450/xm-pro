# 果园管理系统（orchard）

自用果园「**果园数据管理 + 市场分析决策**」系统：FastAPI 后端 + PC 管理后台。以五大类菜单组织功能——生产经营 / 市场洞察 / AI 助手 / 数据展示 / 系统管理。

## 业务基线

- 单果园/单基地起步，核心表预留 `farm_id`，未来可扩多果园/合作社；首版不做 SaaS 多租户。
- 只有一个端：PC 管理后台（管理员、园长、技术员、销售）。
- 重心是数据底座 + 决策辅助：果园基础数据供日常管理与 AI 知识库，采集数据支撑行情分析与前景判断。
- **明确不做**：支付、会员、优惠券、认养、采摘预约、溯源、H5 消费者前台、IoT、商品/SKU 与库存流水。
- 销售台账是记录簿（订单 + 客户），无支付/发货/库存联动，账实核对靠人工。
- AI 只读业务数据，产出草稿，人工确认后才落库。
- 图片走 OSS/R2，不占服务器磁盘。

口径来源：[五大类菜单决策](docs/决策/2026-12-03-功能模块重构-五大类菜单.md)。

## 技术栈

| 端 | 选择 |
| --- | --- |
| 后端 | FastAPI + Python 3.12 + SQLAlchemy 2 async + Alembic |
| 数据库 | 复用主机 PostgreSQL（实例版本为准，当前 18.7；orchard 独立库） |
| 缓存/队列 | 复用主机 Redis（orchard 独立 db index）+ ARQ + APScheduler |
| PC 后台 | React 19 + Vite + TypeScript + Arco Design 2.66 + lucide + ECharts |
| 文件 | OSS/R2 + CDN |
| 部署 | Docker Compose + 1Panel nginx（子路径 `/orchard/`，无 Caddy） |

PC 用 Vite 而不是 Next：内部系统不需要 SSR/SEO，静态产物由 1Panel nginx 托管，共享主机上少一个 Node 进程。数据层与边缘复用主机的理由见[部署口径统一](docs/决策/2026-12-10-部署口径统一-复用共享数据层与1Panel边缘.md)。

## 目录

```text
orchard/
├── apps/
│   ├── api/                 # FastAPI 后端（core/db + auth/masterdata 已就绪）
│   └── orchard-admin-web/   # PC 管理后台（Vite + React 19 + Arco，五大类菜单已就位）
├── packages/shared/         # OpenAPI 类型/请求封装（待建）
├── infra/                   # compose + 1Panel 站点片段 + 备份脚本（待建）
├── docs/
│   ├── 需求/                # 功能清单（五大类）
│   ├── 架构/                # 业务架构 / 系统架构 / 数据模型
│   ├── 模块/                # 功能模块架构（智能决策辅助子系统）
│   ├── 决策/                # 技术决策记录
│   └── 设计/                # UI 设计稿与材质方案
├── AGENTS.md
└── README.md
```

## 快速开始（API）

```bash
cd orchard/apps/api
uv sync
cp .env.example .env
uv run uvicorn app.main:app --reload --port 8000
```

- 健康检查：`GET http://localhost:8000/api/health`
- OpenAPI：`http://localhost:8000/docs`
- 建表与初始账号：`uv run alembic upgrade head && uv run python -m app.modules.auth.seed`
- 检查：`uv run pytest` / `uv run ruff check .` / `uv run mypy app`

## 快速开始（PC 管理后台）

```bash
cd orchard/apps/orchard-admin-web
pnpm install
pnpm dev       # http://localhost:5173，/api 自动代理到 8000
pnpm lint      # oxlint
pnpm build     # tsc -b && vite build
```

## 部署

- 边缘：1Panel nginx 托管 `/orchard/` 静态产物并反代 `/orchard/api/` → `127.0.0.1:8100`。
- 数据层：复用主机 PG/Redis，orchard 独立库 + 独立 db index，不自带容器。
- 详见[系统架构 §6](docs/架构/系统架构.md)与[部署决策](docs/决策/2026-12-10-部署口径统一-复用共享数据层与1Panel边缘.md)。

## 文档

- [文档索引](docs/README.md)
- [系统架构](docs/架构/系统架构.md) / [业务架构](docs/架构/业务架构.md) / [数据模型](docs/架构/数据模型.md)
- [功能清单](docs/需求/功能清单.md)
- [智能决策辅助子系统](docs/模块/智能决策辅助子系统设计.md)
- [AI 协作约束](AGENTS.md)

## 当前状态

- 已完成：架构与需求基线（v0.2，2026-12-10 与代码对齐）；后端基础设施（信封/异常/日志/中间件/CORS/分页/db、雪花 id）；**auth（员工 JWT + RBAC 骨架 + 内置角色 seed）**；**masterdata（果园/地块/品种 CRUD + 软删）**；Alembic 初始迁移；PC 后台登录/路由守卫 + 五大类菜单，三页已端到端跑通。
- UI 完成但仍是 mock：农事排产、收获记录、销售台账、价格趋势、政策资讯、AI 助手、工作台、三类看板、账号与角色、系统参数、AI 配置、推送记录。
- 待建：`production`/`harvest`/`sales`/`report`/`system`/`decision` 模块、`worker`/`scheduler`、子路径部署改造、会话续期口径。
- 下一步：M1 —— 后端 `production` → `harvest` → `sales`；前端三页接真。

> 下一批动手前先看[系统架构 §7 实施路线](docs/架构/系统架构.md)：M1 有三个前置（子路径部署改造、会话口径、台账字段确认）。

> AI生成
