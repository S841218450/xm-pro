# xm-pro

个人自用工具平台。第一个工具：多平台比价（联盟 API 定时刷 + 批量代看拿真价 + 日常浏览校准）。

## 结构

```
xm-pro/
├── apps/
│   ├── portal/          # Next.js 门户与工具前端（React 19 + antd + SCSS Modules）
│   └── server/          # FastAPI 主服务（SQLAlchemy 2 async + Alembic + APScheduler）
├── packages/
│   └── extractor/       # 无依赖页面抽取函数（插件与 browser-worker 共用，只写一份）
└── extension/           # 浏览器插件（规划中，WXT + MV3）
```

## 本地开发

前置：Node >= 22、pnpm、uv、Python 3.12。

```bash
pnpm install                       # 根目录安装 JS 依赖

pnpm dev:portal                    # 前端 http://localhost:3000
pnpm dev:server                    # 后端 http://localhost:8000（文档 /api/docs）

pnpm build:portal                  # 前端生产构建
pnpm test:server                   # 后端 pytest
pnpm lint:portal / lint:server     # 两端 lint
```

后端首次使用：`cp apps/server/.env.example apps/server/.env`。
数据库迁移：`uv run --directory apps/server alembic upgrade head`（当前无版本，建表时生成）。

## 规范

- 开发规范：[docs/development.md](docs/development.md)（所有代码实现的前置约束）
- 决策清单：[docs/dev-spec-options.md](docs/dev-spec-options.md)
- AI 协作约束入口：[AGENTS.md](AGENTS.md)
