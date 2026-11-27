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
│   ├── api/            # FastAPI（已建健康检查骨架）
│   ├── admin/          # PC 管理后台（待初始化）
│   └── h5/             # H5 消费者前台（待初始化）
├── packages/shared/    # OpenAPI 类型/请求封装（待建）
├── infra/              # Compose/Caddy/备份（待建）
├── docs/
│   ├── 架构/果园系统架构.md
│   └── 需求/功能清单.md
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
- 测试：`uv run pytest`

当前 API 只有健康检查；数据库、Redis、认证、业务模块按架构文档逐步接入。

## 文档

- [系统架构](docs/架构/果园系统架构.md)
- [功能清单](docs/需求/功能清单.md)
- [AI 协作约束](AGENTS.md)

## 当前状态

- 已完成：项目目录、架构方案、功能清单、FastAPI 健康检查骨架。
- 待确认：业务模式（鲜果/采摘/认养）、H5 定位（消费者/工人）、支付资质、多果园、数据迁移。
- 待初始化：PC 后台、H5 前台、数据库模型、认证、业务模块、Compose/Caddy。

> 先确认业务模式，再按 M0–M3 做首版闭环；不要一开始把生产、商城、认养、预约、IoT 全做齐。

> AI生成
