---
name: frontend-code-habits
description: 前端编码习惯通用经验，含分区注释、TS 类型纪律、防竞态状态更新、请求纪律、全局提示与二次确认、命名与提交前检查，附 React Vue 框架等价写法映射。编写或审查任何前端业务代码时使用。
---

# 前端编码习惯通用经验

以下习惯与框架无关，React/Vue/Nuxt 通用；末尾附等价写法映射。

## 文件组织与注释

- 文件内用等号分区注释，段落顺序固定：`类型定义 → 校验 Schema → 常量 → 业务逻辑 → 导出`
- 字段、Props、复杂逻辑一律 JSDoc（`/** */`）说明业务含义；前端补充的非后端字段注明"前端补充"
- 关键决策写"为什么"而不是"做了什么"（尤其 ref 同步时机、竞态防御、兼容逻辑）

## TS 类型纪律

1. 接口字段完整标注，可选字段 `?`；枚举状态用字面量联合 + 映射表，禁止散落三元：

```typescript
type Status = 0 | 1 | 2 | 3;
const STATUS_MAP: Record<Status, { label: string; color: string }> = { ... };
```

2. 多模式组件用可辨识联合 Props（`type` 判别），统一入口按 type 分发
3. 受控列表回调用函数式签名 `onChange: Dispatch<SetStateAction<T>>`（Vue 侧即 v-model 双向或 emit 更新函数）
4. 统一返回结构：`{ success: true; data: T } | { success: false; error: string }`，error 直接可展示
5. 边界入参必校验（schema safeParse，失败返回首条 message）；内部函数信任类型不重复校验
6. 禁止 `@ts-ignore`；确需绕过 `(val as unknown as T)` + 注释
7. 全局业务类型集中 `types/` 或 `*.d.ts`，模块内类型就近定义并导出

## 状态更新防竞态（高频错误区）

- 列表/计数更新一律基于最新值（React 函数式 setState；Vue 直接操作响应式对象）
- 异步回调中需要读取"最新 props/state"时，用 ref 缓存 + effect 同步（禁止渲染期赋值 ref）
- 并发上传/多选等场景先检查上限再执行，回调内再校验一次（函数式更新内判断）
- 表单/输入受控，异步结果回填前检查组件是否仍挂载/仍匹配

## 性能与加载习惯

- 重组件/Tab 内容懒挂载：`visited` 标志 + 手动触发首次请求（useRequest manual / defineAsyncComponent）
- 滚动触底分页封装成通用 hook：fetcher + refreshDeps + 容器 ref + 阈值；**失败置 failed 标志停止自动重试 + 提供手动重试入口**
- 路由切换/去重导致的请求取消（`axios.isCancel`）视为空结果，不弹错误

## 提示与确认

- 全局 toast 用单例管理器（而非组件库静态方法）：去重窗口（同内容 1.5s 内不重复）、最大并发条数、未初始化时暂存队列、恢复后补发
- 破坏性操作必须二次确认：行内删除用气泡确认（Popconfirm/Popconfirm 类）包按钮；页面级用 `modal.confirm`（从上下文取实例）
- 错误提示文案面向用户（"加载更多失败，请检查网络后重试"），不暴露原始报错

## 命名不变量

| 对象 | 习惯 |
| --- | --- |
| 组件目录/文件 | 目录名 = 组件名，样式同名同目录 |
| 全局状态 | `useXxxStore`（React/zustand）或 `useXxxStore`（pinia defineStore），桶导出 |
| 业务函数 | 动词开头：`getXxx` `deleteXxx` `submitXxx` |
| 接口清单项 | 驼峰 apiName，注册表统一去重 |
| 自定义逻辑 | hook 以 `use` 开头，composable 同 |

## 安全与提交前检查

- SSR/同构代码访问浏览器 API 必须 `typeof window !== "undefined"` 守卫，或移入客户端生命周期
- 提交前：清除 `console.log`/`debugger`/未处理 TODO（catch 中的 `console.error` 可留）→ 全量类型检查 → 手动走一遍改动业务流程

## 框架等价写法映射

| 习惯 | React | Vue |
| --- | --- | --- |
| 基于最新值更新 | `setList(prev => [...prev, x])` | `list.value.push(x)` / 替换整个 ref |
| 最新值缓存 | `useRef` + `useEffect` 同步 | `ref` 天然最新，无需缓存 |
| 回调缓存 | `useCallback` + 完整依赖 | 无需（模板自动追踪） |
| 副作用守卫 | useEffect 返回清理函数 | `onScopeDispose` / `watch` cleanup |
| 逻辑复用 | 自定义 hook | composable（`useXxx`） |
| 懒挂载 | 条件渲染 + manual useRequest | `defineAsyncComponent` + `v-if` |
