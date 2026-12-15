# xm-pro

个人自用工具平台。第一个工具：多平台比价（联盟 API 定时刷 + 批量代看拿真价 + 日常浏览校准）。

## 当前状态

规范已定；技术选型与架构已给出基线，其中数据库、CI/CD、域名三项待确认。原 demo 已清空，`apps/`、`packages/`、`infra/` 待按架构初始化。

- 技术选型补充：[docs/decisions/2026-11-27-技术选型补充-数据库队列与Agent运行时.md](docs/decisions/2026-11-27-技术选型补充-数据库队列与Agent运行时.md)
- 前端组件库切换：[docs/decisions/2026-11-27-前端组件库切换-ArcoDesign与Next16.md](docs/decisions/2026-11-27-前端组件库切换-ArcoDesign与Next16.md)
- 项目架构：[docs/架构/项目架构.md](docs/架构/项目架构.md)

## 目标结构（代码待初始化）

```
xm-pro/
├── apps/
│   └── portal/          # Next.js 16.4 门户与工具前端（React 19 + Arco Design + lucide-react + SCSS Modules）
├── orchard/
│   └── apps/api/        # FastAPI 后端（SQLAlchemy 2 async + Alembic + ARQ + APScheduler；后端统一落此处）
├── packages/
│   └── extractor/       # 无依赖页面抽取函数（插件与 browser-worker 共用，只写一份）
├── orchard/infra/       # 整体编排 compose + nginx 片段（后端服务级 compose 在 orchard/apps/api/deploy/）
├── docs/                # 规范 + 架构 + 决策归档
└── extension/           # 浏览器插件（规划中，WXT + MV3）
```

## 本地开发（初始化后）

前置：Node >= 22、pnpm、uv、Python 3.12。

```bash
pnpm install                       # 根目录安装 JS 依赖

pnpm dev:portal                    # 前端 http://localhost:3000
pnpm dev:server                    # 后端 http://localhost:8000（文档 /api/docs）

pnpm build:portal                  # 前端生产构建
pnpm test:server                   # 后端 pytest
pnpm lint:portal / lint:server     # 两端 lint
```

后端首次使用：`cp orchard/apps/api/.env.example orchard/apps/api/.env`。
数据库迁移：`uv run --directory orchard/apps/api alembic upgrade head`。

## 规范

- 领域规范：[docs/规范/](docs/规范/)（工程规范 / 前端规范 / 接口规范，所有代码实现的前置约束）
- 项目架构：[docs/架构/项目架构.md](docs/架构/项目架构.md)（运行拓扑 / 模块 / 数据模型 / 容量预算）
- 决策归档：[docs/decisions/](docs/decisions/)
- AI 协作约束入口：[AGENTS.md](AGENTS.md)

> AI生成
