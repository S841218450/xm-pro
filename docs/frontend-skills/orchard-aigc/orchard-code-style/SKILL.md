---
name: orchard-code-style
description: Orchard_AIGC 项目 TypeScript 与 React 编码习惯，含类型定义、组件写法、请求调用、提示与确认规范。编写或修改 src 下任何 TS/TSX 业务代码时使用。
---

# Orchard 代码习惯

本项目的编码习惯速查。强制约束（技术栈禁用项、TS 严格模式等）以根目录 `AGENTS.md` 为准，本文补充实际代码中的惯用写法。框架无关的通用版见全局 skill `frontend-code-habits`，本文为其在本项目的实例化。

## 文件内分区注释

代码按区块组织，用等号分隔注释标记段落，段落顺序固定：

```typescript
// ==================== 类型定义 ====================
// ==================== 验证 Schema ====================   （actions 层）
// ==================== Props 定义 ====================     （组件）
// ==================== 业务逻辑 ====================
```

- 字段、Props、复杂逻辑一律用 `/** JSDoc */` 说明业务含义，而不是裸注释
- 关键决策写明"为什么"，如 `src/components/baseCom/upload/baseUpload.tsx` 中 imagesRef 的同步时机说明

## TS 类型习惯

1. 接口字段完整标注类型，可选字段用 `?`，并为字段写 `/** */` 注释（参考 `src/actions/types.ts` 的 `WorkMessage`）
2. 前端补充的非后端字段，注释中标明"前端补充"或"前端 UI 状态（非后端字段）"
3. 受控列表回调使用函数式签名，方便直接传 setState：

```typescript
onChange: Dispatch<SetStateAction<UploadImageItem[]>>;
```

4. 多模式组件用可辨识联合 Props（`type: "image" | "file"` 区分），统一入口按 type 分发（参考 `BaseUpload`）
5. 枚举状态用字面量联合 + 映射表，不放散落的三元判断：

```typescript
export type WorkStatus = 0 | 1 | 2 | 3 | 4;
export const WORK_STATUS_MAP: Record<WorkStatus, { label: string; color: string }> = { ... };
```

6. 禁止 `@ts-ignore`；确需绕过用 `(val as unknown as T)` 并附注释
7. 全局业务类型放 `src/type/*.d.ts`，模块内类型就近定义并导出

## 组件写法习惯

- 交互组件文件首行声明 `"use client"`；纯展示保持 RSC
- Props interface 与组件分离定义，默认值在解构处给出（`maxImages = 4`）
- 事件处理与依赖回调统一 `useCallback` 包裹，依赖数组写全
- 需要在异步回调中读取"最新 props/state"时，用 ref + effect 同步（禁止渲染期直接赋值 ref，会触发 `Cannot update ref during render`）：

```typescript
const imagesRef = useRef(images);
useEffect(() => { imagesRef.current = images; }, [images]);
```

- 列表更新一律函数式 setState 防并发竞态：`setList((prev) => [...prev, item])`
- 长列表/Tab 内容懒加载：`historyVisited` 标志 + `useRequest({ manual: true })`，首次切换才挂载并拉取（参考 `src/app/creation/page.tsx`）
- 浏览器 API 前必须 `typeof window !== "undefined"` 守卫

## 请求调用习惯

- 组件只调 Actions（`src/actions/*`），不直接调 API；Actions 统一返回 `ActionResult<T>`（`{ success, data } | { success, error }`），error 是可直接展示的中文文案
- Actions 入参用 zod schema 校验（`safeParse` 失败返回第一条 issue 的 message）
- 组件侧用 ahooks `useRequest` 调度，Actions 返回 `success: false` 时 `throw new Error(result.error)` 转入 onError
- 请求被取消（`axios.isCancel(e)`）视为空结果返回成功，不弹错误提示
- GET 参数放 query、POST/PUT/DELETE 放 body，禁止混用

## 提示与确认

- 全局轻提示统一 `messageManager.success/error/warning/info`（`src/utils/messageManager.ts`），禁止 antd 静态方法 `message.xxx`
- 行内删除/清空用 `Popconfirm` 包裹 antd `Button`（`okButtonProps={{ danger: true }}`）；页面级用 `App.useApp()` 解构 `modal.confirm`
- 加载更多失败要有 `loadMoreFailed` 标志停止自动重试，并提供手动重试入口

## 命名习惯

| 对象 | 习惯 | 示例 |
| --- | --- | --- |
| 组件目录 | 目录名与组件同名，SCSS 同名同目录 | `chatInput/chatInput.tsx + chatInput.scss` |
| 组件文件 | 通用/业务组件小驼峰，独立表单类子组件大驼峰 | `aside.tsx`、`AccountLogin.tsx` |
| Store | `useXxxStore`，放 `src/store`，桶导出 | `src/store/index.ts` |
| Actions | 动词开头导出函数 | `getSessionList`、`deleteWork` |
| API 清单 | `apiName` 驼峰命名 | `src/api/module/user.ts` |

## 提交前检查

1. 清除 `console.log`、`debugger`、未处理 TODO（catch 中的 `console.error` 可保留）
2. 改动 API/Actions 全局模块后执行 `pnpm exec tsc --noEmit`
3. 修改 `src/api/module/*` 或 `src/api/config/register.ts` 后必须重启 dev 服务（必要时清空 `.next`）
