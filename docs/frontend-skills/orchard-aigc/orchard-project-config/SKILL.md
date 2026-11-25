---
name: orchard-project-config
description: Orchard_AIGC 工程配置说明，含 Next 16 配置、环境变量、接口代理规则、依赖约定与常见构建问题排查。新建页面、配置接口代理或排查启动构建环境问题时使用。
---

# Orchard 工程配置

框架无关的通用版见全局 skill `frontend-engineering-config`，本文为其在本项目的实例化（含实际代理规则与 Provider 层级）。

## 技术栈基线

| 分类 | 版本与说明 |
| --- | --- |
| 框架 | Next.js 16（`next dev` 默认 Turbopack）+ React 19.2 + App Router，`src/app` 默认 RSC |
| 语言 | TypeScript 5 严格模式（`strict: true`），路径别名 `@/* → ./src/*`，`moduleResolution: bundler` |
| UI | antd v6 + `@ant-design/nextjs-registry`，图标只用 lucide-react（`@ant-design/icons` 已安装但禁用） |
| 状态/请求 | zustand 5（persist）、ahooks（useRequest 等）、axios 全局实例 |
| 动画 | gsap + @gsap/react、animate.css；SSE 流式用自研 `src/utils/sseClient.ts` |
| 工具 | zod（Actions 入参校验）、dayjs（时间）、nprogress（路由进度条）、react-markdown + remark-gfm（Markdown 渲染）、jsencrypt（加密） |
| 包管理 | pnpm（存在 `pnpm-workspace.yaml`） |

## 常用命令

```bash
pnpm dev     # 开发（Turbopack）
pnpm build   # 构建（standalone 输出）
pnpm start   # 生产启动
pnpm lint    # eslint 检查
pnpm exec tsc --noEmit   # 全量类型校验（改全局模块后执行）
```

## next.config.ts 关键配置

- `output: "standalone"`：Docker 自包含部署，配合根目录 `Dockerfile`、`docker-compose.yml`、`Jenkinsfile` CI
- `experimental.cssChunking: true`：CSS 分块优化
- `rewrites()` 接口代理（本地开发免跨域）：

| 前端请求前缀 | 转发目标 | 环境变量 |
| --- | --- | --- |
| `/ai-api/v1/:path*` | AI 后端 | `AI_API_TARGET` |
| `/admin-api/:path*` | 管理后端 | `ADMIN_API_TARGET` |

规则：

- 更精确的路由放 rewrites 数组前面，优先匹配
- 环境变量本地读 `.env.local`，服务器构建读 `.env.production`；改环境变量需重启 dev
- axios 实例的 baseURL 是 `/admin-api`（`src/api/config/index.ts` 统一注入），SSE 直连 `/ai-api` 前缀地址
- API 清单支持接口级 `baseURL` 覆盖（如 py 后端不走 `/admin-api` 前缀）

## 全局 Provider 层级（勿破坏顺序）

`src/app/layout.tsx`：

```
AntdRegistry（SSR 样式注册，必须在最外层）
└─ Providers（ConfigProvider theme + App）
   └─ MessageProvider（向 messageManager 注入 App.useApp 的 message 实例）
      └─ .root-layout（全局 Aside + .main-content）
         └─ RouteGuard（登录守卫）
            └─ PageTransition（页面转场动画）
               └─ children
```

- 新增全局 Context/Provider 时挂在 `src/app/providers.tsx`，不要另起炉灶
- 全局 metadata（标题"巧思"）在 `layout.tsx` 中维护

## eslint

`eslint.config.mjs` 使用 flat config：`eslint-config-next/core-web-vitals` + `eslint-config-next/typescript`，未加额外自定义规则；提交前确保 lint 与 IDE 无红线。

## 高频踩坑速查

| 现象 | 处理 |
| --- | --- |
| 改 `src/api/module/*`、`register.ts` 后方法找不到、HMR 失效 | 重启 dev 服务；无效则删除 `.next` 缓存后重启 |
| 控制台 `content.js`、沉浸式翻译相关报错 | 浏览器扩展注入导致，与项目无关，不修改代码 |
| React 19 `cascading renders` 渲染循环警告 | 改用 useRequest；确需同步 setState 时用 `queueMicrotask` 包裹 |
| antd 静态提示丢失主题样式 | 弃用 `message/Modal.xxx` 静态方法，改用上下文实例与 `messageManager` |
| SSR 报 window/document undefined | 加 `typeof window !== "undefined"` 守卫，逻辑移入 useEffect 或 `"use client"` 组件 |
| 接口 401 循环跳登录 | 检查是否刷新接口自身触发了拦截（`_isRefreshReq` 标记已排除） |
