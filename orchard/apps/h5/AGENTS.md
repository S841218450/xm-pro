# apps/h5 AGENTS（H5 前台约束）

约束范围：本目录（app 待初始化）。继承 [orchard/AGENTS.md](../../AGENTS.md) 全局红线；本文件与其冲突时以本文件为准。

## 技术栈

React 19 + Vite + TypeScript + antd-mobile 5.43 + lucide-react + SCSS Modules。移动优先；不需要 SSR（若后续商品页要 SEO，单独切 Next.js，API 不变）。

## 硬性规则

1. **组件**：antd-mobile；移动优先、安全区适配、图片懒加载；不把 Arco 桌面组件塞进 H5。
2. **工程化**：请求只经 `src/lib/request.ts`（与 PC 同构）；数据 hooks 用 ahooks `useRequest`；lint 用 oxlint。
3. **图标**：应用图标只用 `lucide-react`（16/20）；不 import `antd-mobile-icons`。
4. **数据边界**：会员只访问自己的数据；溯源公开页只消费字段白名单接口。
5. **样式**：SCSS Modules + BEM（嵌套 ≤ 3 层）；移动端不引用 PC 的样式变量文件。

## 完成前检查（初始化后生效）

- `pnpm lint` 与 `pnpm build` 通过；新增请求只走 `lib/request.ts`。
- 移动端体验：安全区、触控目标、图片懒加载已处理。

> AI生成
