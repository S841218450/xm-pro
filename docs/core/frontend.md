# xm-pro 开发规范 · 前端

> 适用范围：`apps/web`。共用约定（命名 / Git / 环境与运行时 / CI 门禁）见 [shared.md](shared.md)；后端见 [backend.md](backend.md)。

---

## 1. 目录结构（features 模式）

```
apps/web/src/
├── app/                   # 路由壳：page/layout 尽量薄，只做组装
├── components/            # 跨工具通用组件
├── features/              # 工具模块，一个工具一个目录
│   └── <tool>/
│       ├── components/    # 本工具私有组件
│       ├── hooks/         # useXxx（useRequest 封装）
│       ├── services.ts    # 类型化请求函数
│       └── types.ts       # 本工具前端类型（通用类型放 lib/）
├── lib/                   # request.ts、工具函数、常量
├── styles/                # _variables.scss / _mixins.scss
└── theme/                 # antd ConfigProvider token
```

---

## 2. 组件规范

### 2.1 组件定义

函数组件；`export function Xxx()` 具名导出（`app/` 的 page/layout 按 Next 惯例 default）；props 用 `interface XxxProps`；禁 `React.FC`。

### 2.2 "use client" 规则（初始化踩坑结论，必须遵守）

凡渲染 antd 组件树的页面/组件一律 `"use client"`。原因：antd v6 的 `Typography` 等"运行时挂属性"型组件在 RSC 代理下为 `undefined`，Server Component 预渲染直接崩溃。Server Component 仅用于纯静态壳层。

### 2.3 请求层

- `lib/request.ts`：基于 openapi-fetch 封装 —— 解包统一信封（成功返回 `data`）、`success=false` 抛 `BizError(code, msg)`、HTTP 401 跳登录、500/网络错误统一 toast
- `features/<tool>/services.ts`：类型化服务函数（`fetchPriceList` 等）；hooks 与组件不直接写请求细节

### 2.4 数据 hooks（v1.0 确定：ahooks useRequest）

```tsx
"use client";
import { useRequest } from "ahooks";
import { fetchPriceList } from "../services";
import { toast } from "@/lib/toast"; // 经 App.useApp() 桥接

export function usePriceList(params: PriceListParams) {
  return useRequest(() => fetchPriceList(params), {
    refreshDeps: [params.page, params.pageSize],
    onError: (e) => toast.error(e.message),
  });
}
// loading / data / error 全部由 useRequest 供给
// 禁止在组件里手写 loading state
```

- 已移除 TanStack Query，不维护两套请求体系
- ahooks 其余工具 hooks（useDebounce / useInterval / useLocalStorageState 等）按需使用；不引入 react-use 等同类库

### 2.5 antd 红线

- `message` / `Modal.confirm` / `notification` 一律经 `App.useApp()` 取用（根布局包 `<AntdApp>`）；禁用静态方法
- 主题只改 ConfigProvider token（`theme/`）；**禁止 SCSS 覆盖 antd 内部类名**
- 表单用 Form instance 受控，不操作 DOM

### 2.6 SCSS / 图表 / 图标

- CSS Modules；颜色/间距/圆角统一 `styles/_variables.scss`；全局样式仅 `globals.scss`；嵌套 ≤ 3 层
- ECharts：统一薄封装 `<Chart option={...} />`；option 写成纯函数 `buildXxxOption(data)` 放 feature 内，可单测
- 图标：仅 lucide-react（尺寸 16/20），不混用 @ant-design/icons

---

## 3. 前端工具链

| 工具     | 配置要点                                                                                       |
| -------- | ---------------------------------------------------------------------------------------------- |
| Prettier | printWidth 100、double quotes、semi                                                            |
| ESLint   | next/core-web-vitals + `simple-import-sort`（第三方 → @别名 → 相对路径）+ 禁 `any`             |
| TS       | strict + `noUncheckedIndexedAccess`；`as` 断言必须注释原因                                     |
| 测试     | Vitest 只测纯逻辑（option 工厂函数/工具函数）；UI 组件不测；覆盖率不设硬指标                   |
