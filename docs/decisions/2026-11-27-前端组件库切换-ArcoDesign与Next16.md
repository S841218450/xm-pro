# 前端组件库切换：Arco Design 与 Next.js 16

- 日期：2026-11-27
- 状态：**已确认**（使用者指定：组件库改 Arco Design、Next.js 用最新稳定版；图标保持 lucide-react）
- 关联：[技术选型 40 项决策定版](2026-11-27-技术选型40项决策定版.md)、[前端规范](../规范/前端规范.md)、[项目架构](../架构/项目架构.md)
- 触发：原 demo 已清空，代码为零，此次切换没有迁移成本

## 1. 版本核实

| 项                     | 结论                                                                 | 依据                                                     |
| ---------------------- | -------------------------------------------------------------------- | -------------------------------------------------------- |
| Next.js                | **16.4.6**（当前 npm latest，初始化锁定具体 patch）                  | `registry.npmjs.org/next/latest`；Node `>=20.9`，peer React `^18.2` 或 `^19` |
| React                  | **19.x**，以 Next 16 官方模板/peer 为准；npm latest 为 19.3.1         | Next 16 使用 React 19.2 特性；项目 Node 22                |
| Arco Design React      | **2.66.19**（当前 npm latest）                                        | `registry.npmjs.org/@arco-design/web-react/latest`；peer React `>=16` |
| React 19 兼容          | Arco 包内含 `es/_util/react-19-adapter`，把 React 19 的 `createRoot` 注入内部渲染器 | 包源码；静态 Message/Notification/Modal 依赖它            |
| TypeScript             | Next 16 要求 `>=5.1`；项目继续 strict                                 | Next 16 升级说明                                          |
| Node.js                | Next 16 最低 20.9；项目继续用 Node 22 LTS                            | Next 16 升级说明                                          |

> 版本依据：`https://registry.npmjs.org/next/latest`、`https://registry.npmjs.org/@arco-design%2fweb-react/latest`、`https://nextjs.org/blog/next-16`（2026-11-27 读取）。

Next.js 16 与本项目相关的变化：

- Turbopack 成为默认打包器；自定义 webpack 才需要 `--webpack`。
- `next lint` 已移除，`next build` 不再自动跑 lint；lint 改用 ESLint CLI。
- `params`、`searchParams`、`cookies()`、`headers()` 必须异步访问。
- `middleware.ts` 更名为 `proxy.ts`（本项目首版不使用）。
- `next/image` 的默认尺寸/质量/缓存策略有变化；用到时显式写 `width/height/sizes`。

## 2. 决定

1. **Next.js 16.4.x + React 19.x + TypeScript strict**；初始化时锁 `next` 与 `react` 的具体 patch，不写 `latest` 浮动版本。
2. **组件库改为 `@arco-design/web-react` 2.66.x**；移除 antd、`@ant-design/icons`，不保留两套组件库；**lucide-react 保留为应用图标库**。
3. **`ArcoProvider` 作为唯一客户端入口**：`"use client"` + `ConfigProvider` + `Message.useMessage` / `Notification.useNotification` / `Modal.useModal` 的 contextHolder。
4. **React 19 适配器只引一次**：在 `ArcoProvider` 顶部 `import "@arco-design/web-react/es/_util/react-19-adapter";`，确保任何静态反馈调用前已执行。
5. **业务代码不用静态反馈方法**：统一经 `useArcoFeedback()` 取 `message / notification / modal`；非组件模块（如 `lib/request.ts`）通过 `lib/toast.ts` 桥接。
6. **主题用 Arco 自己的能力**：`ConfigProvider theme={{ primaryColor, successColor, warningColor, dangerColor }}` + Arco CSS 变量（`--arcoblue-6` 等）；禁止 SCSS 覆盖 `.arco-*` 内部类名。
7. **图标保持 lucide-react**：应用图标只用 lucide（尺寸 16/20），不引入 Arco Icons 作为业务图标源；Arco 组件内部图标不属于应用图标，需要替换时传 lucide 节点。
8. **Lint 用 ESLint CLI**：`pnpm lint:portal` 执行 `eslint .`，不再依赖 `next lint`；Next 16 的 `eslint-config-next` 使用 flat config。
9. **保留**：ahooks `useRequest`、ECharts、SCSS Modules、dayjs、openapi-fetch；禁 Tailwind 不变。

## 3. 为什么这样选

- **Arco 是 CSS 类组件库，不做 CSS-in-JS 注入**：不需要 antd 那类 SSR 样式注册器；在 Next 16 App Router 下只需处理客户端边界和全局 CSS 引入，少一层样式运行时。
- **Arco 有明确的 React 19 兼容入口**：`react-19-adapter` 解决 React 19 不再从 `react-dom` 导出 `createRoot` 的问题；静态反馈组件和 hooks 都能用。仍以实际构建/交互验证为准。
- **Next 16 是当前最新稳定版**：Turbopack 默认，构建更快；对 4G 服务器/本地构建都更友好。代价是 `next lint` 移除、异步 API 等破坏性变化，已写入规范。
- **不保留 antd 兼容层**：代码为零，保留双组件库只会增加包体、主题和规范分裂；一次性切换成本最低。

## 4. 对既有规范的影响

| 文件/条目 | 原口径 | 新口径 |
| --- | --- | --- |
| 40 项决策 5.2 | antd 组件树 `"use client"` | Arco 组件树 `"use client"`；根 layout 用 `ArcoProvider` |
| 40 项决策 5.5 | `App.useApp()` + antd token | `useArcoFeedback()` + ConfigProvider theme/CSS 变量 |
| 40 项决策 5.8 | 仅 lucide-react | 保持仅 lucide-react；不直接用 `@arco-design/web-react/icon` 作为业务图标 |
| 前端规范 §3/§6/§7 | antd 红线、lucide | Arco 红线、lucide 保留、Next 16 注意事项 |
| 工程规范 §1.2/§4/§5 | antd theme、`next lint`、antd dayjs | Arco theme、ESLint CLI、Arco dayjs |
| AGENTS/README | antd v6 | Arco 2.66 + Next 16.4 |
| 项目架构 §1/§4/§14 | 只写 Next.js 门户 | 补 Next.js 16.4 + Arco + React 19 兼容验证项 |

40 项决策原文保留作历史记录，顶部加指针；具体实现以本决策和《前端规范》为准。

## 5. 初始化/验收时必须验证

0. `create-next-app@latest` 使用自定义选项：TypeScript / ESLint / 不用 React Compiler / **不用 Tailwind** / 使用 `src/` / App Router / 不用 Cache Components / 别名 `@/*`；不要直接接受 recommended defaults。
1. `pnpm build:portal` 在 Next 16.4 + Turbopack 下通过，`output: "standalone"` 产物可启动。
2. 根 layout 为 Server Component，`ArcoProvider` 为 Client Component；页面不出现 “useState only works in Client Component” 之类错误。
3. `ArcoProvider` 中 adapter 先于任何 `Message/Notification/Modal` 调用执行；静态调用与 hooks 两种路径都实测一次。
4. `Message.useMessage` / `Notification.useNotification` / `Modal.useModal` 的 holder 已渲染，反馈可见且主题/语言正确。
5. `Form.useForm()`、`Table` 受控分页/排序、`Select`/`DatePicker` 弹层在 React 19 下工作正常。
6. `pnpm lint:portal` 使用 `eslint .` 通过；确认 `next lint` 不再被调用。
7. 生产构建 CSS 顺序正确，Arco 全局样式只引入一次，页面自有 SCSS 不被 `.arco-*` 覆盖规则污染。
8. Node 22 下 `next dev` / `next build` / `next start` 均可用。

## 6. 风险与回退

- **Arco 对 React 19 的兼容不是“官方声明支持 19”这么强**：peer 只写 `>=16`，靠 adapter 补齐 `createRoot`；若某个组件在 React 19.3 下异常，先记录具体组件与复现，再评估锁定 Arco 版本或等价替代，不擅自降 Next major。
- **Arco 全量 CSS 体积**：首版直接引入 `dist/css/arco.css`，简单可靠；后续再评估按组件 CSS 或按需方案，不在首版增加 less-loader 自定义构建。
- **Next 16 破坏性变化**：`next lint` 移除、异步 `params`、Turbopack 默认；CI 与脚手架必须按新口径写，不能套旧模板。
- **主题能力**：Arco 的 Design Lab/less-loader 定制更完整；本项目先用 ConfigProvider + CSS 变量，避免在 Next 16 里引入自定义 Less 构建链。

## 7. 不在本次范围

- 不初始化 `apps/portal` 代码，不升级任何现有依赖锁文件（当前无代码）。
- 不引入 Arco Pro 模板、不引入 Less 自定义主题构建、不引入第二套图标库。
- 不改变后端、数据库、队列、Agent/MCP 方案。

> AI生成
