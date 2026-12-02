# 果园 PC 管理后台（orchard-admin-web）

React 19 + Vite + TypeScript + Arco Design。业务页面按 `orchard/docs/架构/系统架构.md` 批次接入，本目录当前只含基础脚手架。

## 技术栈

| 项 | 说明 |
| --- | --- |
| 框架 | React 19 + Vite + TypeScript strict（`noUncheckedIndexedAccess`） |
| 组件库 | Arco Design 2.66.19（`react-19-adapter` 仅在 ArcoProvider 引入一次） |
| 图标 | lucide-react（应用图标唯一来源，尺寸 16/20） |
| 路由 | react-router 8 |
| 数据 | ahooks `useRequest`，请求走 `src/lib/request.ts` |
| 样式 | SCSS Modules（变量 `_variables.scss` / mixin `_mixins.scss`） |
| Lint | oxlint（规则见 `.oxlintrc.json`） |

## 本地开发

```bash
pnpm install
pnpm dev       # http://localhost:5173，/api 代理到 http://localhost:8000（后端需先启动）
pnpm lint      # oxlint
pnpm build     # tsc -b && vite build
```

代理目标可用 `.env` 的 `VITE_API_PROXY_TARGET` 覆盖。

## 目录

```text
src/
├── main.tsx               # 入口：ArcoProvider + 路由
├── App.tsx                # 路由表（薄壳）
├── components/
│   ├── ArcoProvider.tsx   # Arco 全局边界：全量 CSS / adapter / 反馈 holder
│   ├── arco-feedback.ts   # useArcoFeedback + FeedbackContext
│   ├── AppLayout/         # 后台壳：顶栏 + 侧边菜单 + 内容区
│   └── NotFoundPage.tsx
├── features/              # 业务模块（一个功能一个目录）
│   ├── auth/              # 登录（占位，M0 接入认证后替换）
│   └── dashboard/         # 工作台（服务状态 + 反馈组件自检）
├── lib/
│   ├── request.ts         # 统一请求：信封解包 / BizError / 401 跳登录
│   ├── toast.ts           # 非组件模块的 message 桥
│   ├── logger.ts          # 前端轻量日志
│   └── utils.ts           # 时间格式化等工具
├── styles/                # _variables.scss / _mixins.scss / index.scss
└── theme/arco-theme.ts    # Arco 主题 token（primaryColor）
```

## 硬性约束（与 orchard/AGENTS.md 一致）

- 反馈组件只走 `useArcoFeedback()`，禁止 `Message.success()` 等静态方法；非组件模块走 `lib/toast.ts`。
- 主题只改 ConfigProvider theme / CSS 变量；禁止 SCSS 覆盖 `.arco-*` 内部类名。
- 应用图标只用 lucide-react；不 import `@arco-design/web-react/icon`。
- 请求只经 `lib/request.ts`；loading/data 交由 ahooks `useRequest`。
- 新增业务目录放 `features/<module>/`，样式用同名 `.module.scss`。

> AI生成
