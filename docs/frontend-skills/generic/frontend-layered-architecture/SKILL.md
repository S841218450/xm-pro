---
name: frontend-layered-architecture
description: 前端分层架构与数据流通用经验，含 API 清单、请求实例、业务编排、状态、hooks 各层职责边界，组件归类决策与 SSE 流式模式，附 React Vue Nuxt NestJS 框架映射。新增功能模块、确定代码归属或设计数据流时使用。
---

# 前端分层架构通用经验

框架只是轮子（React/Vue/Nuxt/Next/NestJS），分层思想与职责边界不变。任何新项目按此地图归位代码。

## 六层地图（自下而上）

```
L1 接口清单层   声明式定义每个接口（url/方法/名称/前缀），不写调用逻辑
L2 请求实例层   axios/fetch 封装 + 拦截器（鉴权/刷新/进度/去重/错误码统一处理）
L3 业务编排层   入参 schema 校验 → 调 L1 生成的方法 → try/catch 包装统一返回
L4 全局状态层   仅承载跨组件/跨页面共享状态
L5 逻辑复用层   自定义 hook / composable，封装可复用行为
L6 视图层       组件与页面，只组合 L3/L4/L5，不触碰 L1/L2
```

职责边界与禁止事项：

1. **L1 清单层**：只写声明（如 `{ url, name, method, baseURL? }`），集中注册并做重名检查；新增接口先加清单
2. **L2 实例层**：拦截器统一处理 token 注入、401 刷新重试队列、全局 loading/进度条、重复请求取消、业务错误码拦截。业务代码不得重复实现这些横切逻辑
3. **L3 编排层**：所有对外返回统一结构 `{ success, data } | { success, error }`，error 为可直接展示的文案；入参用 schema（zod/valibot/class-validator）校验；请求被取消视为空数据成功，不弹错
4. **L4 状态层**：跨组件共享才进全局 store，同一份数据只在一处维护；组件局部状态不上升
5. **L5 复用层**：分页、表单、流式连接等行为封装成 hook/composable；hook 只做行为，不做业务常量
6. **L6 视图层**：禁止直接 import L1/L2；禁止手写 loading/异常捕获（交给 useRequest/useAsyncData 等调度器）

组件传参纪律：GET 参数放 query，POST/PUT/DELETE 放 body；禁止混用。

## 组件归类决策树

```
新组件
├─ 无业务语义、多项目/多页面复用？ → 基础组件目录（ui/base）
├─ 挂在根布局、全站生效？ → layout 目录（导航/守卫/转场/骨架）
├─ 全局唯一实例或全局功能？ → core 目录（全局 loading、第三方登录等）
├─ 服务单一业务域？ → 业务域目录（chat/、creation/…）
└─ 仅一个页面使用？ → 页面私有 components/ 子目录，禁止提前上收
```

组件命名不变量：目录名 = 组件名；样式文件与组件同名同目录；多模式组件用可辨识联合 Props（`type` 判别字段）+ 统一分发入口。

## 状态管理模式

- **持久化**：登录态等需持久化的 store，用 persist + `partialize` 只存必要字段，避免全量落盘
- **一次性跨页携带**（跳转带数据）：`setInitialData(数据)` → 目标页读取 → `clearInitialData()` 消费后清除，防刷新/返回残留
- **消费型回调**：`requestXxx(data)` 写入 → 目标组件 watch/消费 → `clearXxx()` 清除

## 流式数据四段模式（SSE/WebSocket 通用）

```
传输客户端    fetch/WS 封装：指数退避重连、最大重试次数、心跳超时检测、Last-Event-ID 续传
  → 通用连接 hook   连接生命周期管理、响应式状态（重连中/重试次数）、自动注入最新 token
    → 业务状态机 hook  消息状态流转（pending/loading/success/error）、更新列表/Store
      → 语义化方法      submitXxx / retryXxx / regenerateXxx，组件只调语义方法
```

组件永不直接操作传输层；重连/心跳参数可配置；卸载时永久断开。

## 框架映射表

| 职责 | React / Next | Vue / Nuxt | NestJS（后端同构） |
| --- | --- | --- | --- |
| L1 接口清单 | api 清单数组 + 生成器，或 OpenAPI 生成 | 同左 | Controller + DTO |
| L2 请求实例 | axios 实例 + 拦截器 | 同左 | Interceptor / Guard |
| L3 业务编排 | actions / services | services / stores actions | Service |
| L4 全局状态 | zustand / context | pinia | — |
| L5 逻辑复用 | 自定义 hook | composable | 可注入 Provider |
| 入参校验 | zod / valibot | zod / valibot | class-validator / zod |
| 请求调度 | ahooks useRequest | vue-request / useAsyncData | — |
| 路由守卫 | 布局内守卫组件 / middleware | middleware / 路由守卫 | Guard |

换框架 = 换左中右三列的词，行不变。新项目先建 L1/L2 骨架与统一返回结构，再写业务。
