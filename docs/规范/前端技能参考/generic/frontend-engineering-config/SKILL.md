---
name: frontend-engineering-config
description: 前端工程配置通用经验，含接口代理规则、Provider 层级顺序、环境变量约定、路径别名与常见构建运行问题排查，附 Next Nuxt Vite 代理配置映射。初始化项目、配置接口代理或排查环境问题时使用。
---

# 前端工程配置通用经验

## 接口代理模式（开发环境免跨域）

统一模式：前端只请求自家前缀 → dev server 按前缀代理到环境变量指向的后端：

- `/api/admin/*` → `ADMIN_API_TARGET`，`/api/ai/*` → `AI_API_TARGET`（命名按项目调整）
- **更精确（更长）的路由必须放在代理规则数组前面**，优先匹配
- 环境变量约定：本地 `.env.local`（不入库），服务器构建 `.env.production`；改环境变量/代理配置后必须重启 dev server
- 请求封装的 baseURL 用代理前缀（如 `/api/admin`），而不是后端真实地址；个别特殊后端支持清单级 baseURL 覆盖
- 生产环境：同域部署或网关转发，代理前缀路径不变，前端代码零改动

## Provider / 插件层级顺序（SSR 与 SPA 通用）

根入口按固定顺序包裹，新增全局 Provider 挂在统一位置，不打乱次序：

```
样式注册（SSR 首屏样式 / unhead）
 → 主题（组件库 ConfigProvider / theme 插件）
  → 全局上下文（App 壳 + message/modal 上下文注入）
   → 全局提示管理器（把上下文实例交给单例管理器）
    → 全局布局框架（导航 + 主内容区）
     → 路由守卫（登录态校验）
      → 页面转场动画
       → 页面内容
```

要点：静态方法（`message.xxx`/`ElMessage` 裸调）会丢主题与上下文，必须经"上下文实例 → 注入单例管理器"链路供全项目调用。

## 基础工程约定

- 路径别名 `@/* → src/*`（tsconfig + 构建工具双侧配置），全项目禁止相对路径跨层引用
- TS 严格模式常开；lint 用官方推荐集（如 next/core-web-vitals + ts 规则），不自造重复规则
- 包管理器单一化（pnpm/npm/yarn 二选一），锁文件入库
- 类型检查独立于构建可单独执行（`tsc --noEmit` / `vue-tsc --noEmit`），改全局模块后必跑

## 常见问题排查速查（跨框架通用）

| 现象 | 处理 |
| --- | --- |
| 改请求封装/注册文件/全局模块后 HMR 失效、方法找不到 | 重启 dev server；无效则清构建缓存（`.next`/`node_modules/.vite`）后重启 |
| 控制台 `content.js` 等来源不明报错 | 浏览器扩展（如沉浸式翻译）注入导致，与项目无关，不修改代码 |
| SSR 报 `window/document is not defined` | 加 `typeof window !== "undefined"` 守卫，或逻辑移入客户端生命周期/useEffect |
| 渲染循环警告（"cascading renders"/Maximum update depth） | 改用请求调度器管理 loading；确需同步 setState 用微任务（queueMicrotask/nextTick）包裹 |
| 轻提示/弹窗丢失主题样式 | 停用组件库静态方法，改上下文实例 + 全局单例管理器 |
| 流式接口 401 循环跳登录 | 刷新接口自身要打标跳过刷新拦截（`_isRefreshReq` 类标记） |
| 代理生效但接口 404 | 检查前缀精确度与规则顺序；确认后端目标环境变量已加载 |

## 提交前校验流程

1. IDE 无类型红线 → 2. 全量类型检查 → 3. lint 通过 → 4. 改过 API/代理/全局配置则重启服务手动验证 → 5. 清调试代码后提交

```text
IDE 无类型红线
        ↓
全量类型检查 → lint 通过
        ↓ 改过 API / 代理 / 全局配置
重启服务手动验证
        ↓
清调试代码 → 提交
```

## 代理配置框架映射

| 框架 | 配置位置 |
| --- | --- |
| Next.js | `next.config.ts` 的 `rewrites()`，source 前缀 → `${env 目标}/:path*` |
| Nuxt | `nuxt.config.ts` 的 `nitro.devProxy` 或 `routeRules`；服务端路由可用 `server/api` 转发 |
| Vite（SPA） | `vite.config.ts` 的 `server.proxy`，key 前缀 → `env 目标`，配 `changeOrigin` |
| NestJS（做 BFF 层） | 全局前缀 + 网关/HttpModule 转发，或直接暴露 CORS + 网关统一 |
