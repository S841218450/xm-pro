# apps/orchard-admin-web AGENTS（PC 后台约束）

约束范围：本目录。继承 [orchard/AGENTS.md](../../AGENTS.md) 全局红线（图标/数据契约/文档流程）；本文件与其冲突时以本文件为准。

## 技术栈

React 19 + Vite + TypeScript + Arco Design 2.66 + `react-19-adapter` + lucide-react + ECharts + SCSS Modules。内部系统不做 SSR/SEO，静态构建由 1Panel nginx 托管，部署在站点子路径 `/orchard/` 下。

## 部署约束（与后端共享）

- 生产构建按子路径：`vite.config.ts` 的 `base` 为 `/orchard/`，`BrowserRouter` 的 `basename` 为 `/orchard`，`VITE_API_BASE` 为 `/orchard/api`（M1 前完成改造，当前开发态仍是 `/api` 代理 8000）。
- 开发态保持 `/api` → `http://localhost:8000` 代理，不要为本地开发引入跨域配置。
- 口径见[系统架构 §6.2](../../docs/架构/系统架构.md)与[部署决策](../../docs/决策/2026-12-10-部署口径统一-复用共享数据层与1Panel边缘.md)。

## 硬性规则

1. **组件**：Arco Design + `react-19-adapter`；主题用 ConfigProvider theme/CSS 变量；不覆盖 `.arco-*` 内部类名；反馈组件只走 `useArcoFeedback()`，非组件模块经 `lib/toast.ts` 桥接。
2. **工程化**：前端请求只经 `src/lib/request.ts`（信封解包/BizError/401 跳登录）；数据 hooks 用 ahooks `useRequest`，禁止手写 loading state；lint 用 oxlint，构建前 `tsc -b` 必须通过。
3. **结构**：页面按文件夹归类——`features/<module>/<page>/<Page>.tsx`（页面专属样式同目录）；模块级共享（`types.ts`/`services.ts`/共享 scss）留在模块根；单页模块不再向下嵌套。
4. **图标**：应用图标只用 `lucide-react`（16/20）；不 import `@arco-design/web-react/icon`。
5. **日志**：不建前端日志系统（不做日志采集/埋点上报），错误提示统一走 `toast` / `useArcoFeedback`。
6. **图表**：ECharts 统一薄封装 `<Chart option>`；option 写成纯函数 `buildXxxOption(data)` 放 feature 内，便于单测。
7. **样式**：SCSS Modules + BEM（`block__element--modifier`，嵌套 ≤ 3 层）；共享 scss 在 `src/assets/styles/`（`_variables.scss` / `_mixins.scss` / 全局 `index.scss`），经 `@/assets/styles/*` 引用；颜色/间距/圆角/阴影统一 `_variables.scss`。**字体**：全局字体是自托管 MiSans 可变字体（`misans` 包，在 `main.tsx` 引入，栈首 `"MiSans VF"`）；不得在业务代码里另写 font-family，数字用 `font-variant-numeric: tabular-nums` 而非 monospace 栈。**筛选栏**：筛选控件统一用 `components/FilterField` 包裹（软底沉浸风，规格见 `orchard/docs/设计/2026-12-05-筛选输入框高级感方案.html` 方案 B）；不得手写裸 `Input.Search`/`Select` 筛选。

## 常用命令

```bash
# 在仓库根执行（@orchard/shared 走 workspace，--dir/cd 会触发孤立安装失败）
pnpm --filter orchard-admin-web dev    # 5173，/api 代理到 8000
pnpm --filter orchard-admin-web lint   # oxlint
pnpm --filter orchard-admin-web build  # tsc -b && vite build
```

## 完成前检查

- `pnpm lint` 与 `pnpm build` 通过；新增请求只走 `lib/request.ts`。
- 新增接口的调用有类型（OpenAPI 生成类型）；无手写 loading state。
- 没有覆盖 `.arco-*` 内部类名；没有静态调用 message/Modal。
- 没有把密钥、OSS 私钥写进前端代码或 `.env`（仅非敏感值）。

> AI生成
