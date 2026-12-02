# 果园管理系统（orchard）

自营果园「生产管护 → 采收 → 库存 → 销售 → 溯源」一体化系统：FastAPI 后端 + PC 管理后台 + H5 消费者前台。

## 业务基线

- 单果园/单基地起步，核心表预留 `farm_id`，未来可扩多果园/合作社；首版不做 SaaS 多租户。
- PC 后台：管理员、园长、技术员、仓管、销售、财务、工人。
- H5 前台：消费者/游客，看果园、买果、采摘预约、认养、查溯源、看订单。
- 首版不接 IoT/政府溯源平台；图片走 OSS/R2，不占服务器磁盘。
- 默认按“综合型”设计，但首版建议先做“生产 + 采收 + 库存 + 订单/线下收款 + 溯源”，认养/预约按业务决定是否提前。

## 技术栈

| 端 | 选择 |
| --- | --- |
| 后端 | FastAPI + Python 3.12 + SQLAlchemy 2 async + Alembic |
| 数据库 | PostgreSQL 17 |
| 缓存/队列 | Redis 7 + ARQ + APScheduler |
| PC 后台 | React 19 + Vite + TypeScript + Arco Design 2.66 + lucide + ECharts |
| H5 前台 | React 19 + Vite + TypeScript + antd-mobile 5.43 + lucide |
| 文件 | OSS/R2 + CDN |
| 部署 | Docker Compose + Caddy |

PC/H5 用 Vite 而不是 Next：后台与 H5 首版不需要 SSR/SEO，静态部署少一个 Node 进程，4G 机器更轻；若后续 H5 需要 SEO，可单独切 Next.js + antd-mobile，API 不变。

## 目录

```text
orchard/
├── apps/
│   ├── api/                 # FastAPI 后端（基础设施已就绪）
│   ├── orchard-admin-web/   # PC 管理后台（Vite + React 19 + Arco，基础设施已就绪）
│   └── h5/                 # H5 消费者前台（待初始化）
├── packages/shared/         # OpenAPI 类型/请求封装（待建）
├── infra/                   # Compose/Caddy/备份（待建）
├── docs/
│   ├── 需求/                # 功能清单
│   ├── 架构/                # 业务架构 / 系统架构 / 数据模型
│   ├── 模块/                # 功能模块架构（智能决策辅助子系统）
│   └── 决策/                # 技术决策记录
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

后端 API 基础设施已就绪：统一信封、异常处理、请求 ID 中间件、访问日志（loguru）、CORS、分页工具、数据库引擎/会话/基类。业务模块按架构 M1+ 批次接入。

## 文档

- [文档索引](docs/README.md)
- [系统架构](docs/架构/系统架构.md)
- [业务架构](docs/架构/业务架构.md)
- [数据模型](docs/架构/数据模型.md)
- [智能决策辅助子系统](docs/模块/智能决策辅助子系统设计.md)
- [功能清单](docs/需求/功能清单.md)
- [AI 协作约束](AGENTS.md)

## 当前状态

- 已完成：架构方案、功能清单、后端基础设施（信封/异常/日志/中间件/CORS/分页/db、雪花 id）；**auth 模块（员工 JWT 登录 + RBAC 骨架 + 内置角色/超管 seed）**；**masterdata 模块（果园/地块/品种 CRUD + 软删）**；**Alembic 初始迁移**；PC 后台（登录/路由守卫/登出 + 果园/地块/品种页面，已端到端跑通）。
- 待确认：业务模式（鲜果/采摘/认养）、H5 定位（消费者/工人）、支付资质、多果园、数据迁移。
- 下一步：后端 `production` 模块（生产计划/农事任务，M1）；H5 初始化待 §12 确认；审计、Redis 会话、Compose/Caddy 待建。

> 先确认业务模式，再按 M0–M3 做首版闭环；不要一开始把生产、商城、认养、预约、IoT 全做齐。

> AI生成
