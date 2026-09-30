# AGENTS.md

xm-pro 个人自用工具平台。AI 协作与人工开发共同遵守的规范入口，完整规范见 [docs/development.md](docs/development.md)。

## 技术栈

- 前端：React 19 + Next.js(App Router) + TypeScript strict + antd v6 + ahooks + ECharts + SCSS Modules（禁 Tailwind）
- 后端：FastAPI + uv + SQLAlchemy 2 async + Alembic + APScheduler + loguru
- 包管理：pnpm workspaces（JS）/ uv（Python）；Node ≥ 22 / Python 3.12

## 硬性规则（违反即返工）

1. **统一信封**：所有业务接口返回 `{success, code, data, msg}`；业务错误 HTTP 200 + code 1001+；仅 `/api/health` 豁免。路由必须标 `response_model=Envelope[XxxOut]`。
2. **use client**：渲染 antd 组件树的页面/组件一律 `"use client"`（antd v6 Typography 等在 RSC 下为 undefined）。
3. **请求**：只经 `lib/request.ts`（解包信封/抛 BizError/401 跳登录）；hooks 用 ahooks `useRequest`，禁止手写 loading state；TanStack Query 已移除勿引入。
4. **antd 红线**：message/Modal 经 `App.useApp()`；只改 theme token，禁止 SCSS 覆盖 antd 内部类名。
5. **抽取逻辑只写一份**：页面解析只能写在 `packages/extractor/`（无依赖纯 JS），Python 侧经 evaluate 复用，禁止重写。
6. **命名**：组件 PascalCase.tsx；其余 camelCase；SCSS 用 BEM ≤ 3 层嵌套；DB 表名单数 snake_case；API 资源复数 kebab-case；TS 禁 enum（用 as const）。
7. **提交**：`type(scope): 中文描述`，scope ∈ portal/server/extractor/extension/infra；feature 分支 + squash merge。
8. **错误码**：新模块先在 development.md 附录 A 申请 100 段位再使用。
9. **密钥**：永不进仓库（.env gitignore，example 提交）。
10. **迁移**：alembic autogenerate 后必须人工审查再提交。

## 常用命令

```bash
pnpm dev:portal        # 前端 :3000
pnpm dev:server        # 后端 :8000（/api/docs）
pnpm build:portal      # 前端构建
pnpm test:server       # pytest
pnpm lint:portal       # eslint
pnpm lint:server       # ruff
```
