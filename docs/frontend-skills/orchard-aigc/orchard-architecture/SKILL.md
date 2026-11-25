---
name: orchard-architecture
description: Orchard_AIGC 分层架构与组件功能分类地图，含 api、actions、store、hooks、utils 职责边界与目录索引。新增功能模块、确定代码归属位置或理解数据流时使用。
---

# Orchard 架构与组件分类

框架无关的通用版见全局 skill `frontend-layered-architecture`，本文为其在本项目的实例化（含实际目录与文件索引）。

## 目录总览

```
src/
├── api/          # 接口定义层（声明式清单 + axios 实例）
│   ├── module/   # 按业务域拆分的 API 清单
│   └── config/   # request.ts 实例与拦截器、register.ts 注册、index.ts 调用器生成
├── actions/      # 业务编排层（zod 校验 + ActionResult 返回）
├── store/        # zustand 全局状态（user/chat/creation/loading）
├── hooks/        # 自定义 Hook（useAuth/useInfiniteList/SSEhooks/）
├── utils/        # 纯工具与单例服务
├── constants/    # 常量（assets 图标映射、creationModel）
├── type/         # 全局 .d.ts 业务类型
├── style/        # 全局样式（core 工具类 + basePage 页面骨架）
└── components/   # 全局组件（按业务域分目录）
```

## 请求链路（必须走完整分层）

```
组件（useRequest）
  → actions/xxx.ts（zod 校验 → API.xxx → try/catch 包装 ActionResult<T>）
    → API（api/index.ts 单例，由清单自动生成调用方法）
      → module/xxx.ts 声明清单 → request.ts axios 实例（拦截器统一处理）
```

各层职责与规则：

1. **module 层**（`src/api/module/*.ts`）：只写声明清单 `{ url, apiName, type, baseUrl?, pathParams?, baseURL? }`，默认导出映射后的数组；新增模块必须在 `config/register.ts` 的 `modules` 数组中注册
2. **config 层**：`createApiCallerObject` 自动生成 `API.apiName(params)`；GET 参数走 query，其余走 body；默认 baseURL `/admin-api`，清单可用 `baseURL` 覆盖
3. **拦截器**（`config/request.ts`）已统一处理，业务代码不要重复实现：Bearer token 注入、401 刷新重试队列（订阅等待）、NProgress 进度条、全局 loading（loading store）、重复请求取消（`requestQueue`）、业务 code 非 200/1001 拦截并 `messageManager.error`
4. **actions 层**：入参 zod safeParse、返回 `ActionResult<T>`、取消请求（`axios.isCancel`）返回空数据成功
5. **组件层**：只经 ahooks `useRequest` 调 Actions，禁止直接 import API、禁止 useEffect 手写 loading/异常

新增接口的完整步骤：module 清单加条目 →（若新模块）register.ts 注册 → actions 写 zod schema 与编排函数 → 组件 useRequest 调用 → 重启 dev 验证。

## Store 分类（跨组件共享才入 store）

| Store | 用途 | 要点 |
| --- | --- | --- |
| `useUserStore` | 登录态、token、用户信息 | `persist` 持久化（name `user-storage`）+ `partialize` 只存必要字段；`logout` 内聚后端登出与第三方登出 |
| `useChatStore` | 聊天会话共享状态 | — |
| `useCreationEditStore` | 创作页跨组件一次性数据 | **消费型模式**：`setInitialData` 写入 → 目标组件读取 → `clearInitialData` 清除防刷新残留 |
| `useLoadingStore` | 全局请求 loading | 由拦截器驱动，业务不要手动调用 |

规则：同一份数据只在一个 store 维护；纯组件局部状态用 `useState`；所有 store 经 `src/store/index.ts` 桶导出引用。

## Hooks 分类

| Hook | 位置 | 用途 |
| --- | --- | --- |
| `useAuth` | `src/hooks/useAuth.ts` | 登录/登出流程编排 |
| `useInfiniteList` | `src/hooks/useInfiniteList.ts` | 滚动触底分页列表（fetcher + refreshDeps + containerRef + 失败停止/重试），列表页优先复用 |
| `useSSE` | `src/hooks/SSEhooks/useSSE.ts` | 通用 SSE 连接（指数退避重连、心跳超时、Last-Event-ID 续传、自动注入最新 token） |
| `useChatSSE` / `useCreationSSE` | `src/hooks/SSEhooks/` | 业务封装：维护消息状态机（pending/loading/success/error），组件只拿回调 |

新 Hook 放对应子目录并在 `src/hooks/index.ts` 桶导出。

## 组件功能分类（src/components）

| 目录 | 分类 | 现有组件 | 归类标准 |
| --- | --- | --- | --- |
| `baseCom/` | 跨业务基础组件 | `baseUpload`（图片/文件双模式上传，可辨识联合 Props）、`radioGraph`、`imageEdit` | 无业务语义、多页面复用、Props 泛化 |
| `layout/` | 全局框架 | `Aside`（侧边导航）、`Header`、`PageTransition`（GSAP 页面转场）、`RouteGuard` | 挂在根布局、全站生效 |
| `core/` | 全局单例性质 | `loadding`（全局 loading）、`thirdlogin`（第三方登录） | 全局唯一实例或全局功能 |
| `chat/` `creation/` `home/` `userCenter/` | 业务域组件 | chatMain/chatInput/chatContent/thinkBlock、promptInput/example、inputArea/materialList/backGround、pageBackground | 服务单一业务域，放对应域目录 |

新组件归类决策：多域复用进 `baseCom`；全站框架进 `layout`；仅一个页面用则放 `src/app/<页面>/components/`，不要提前上收到全局。

## 页面组织（src/app）

- 页面目录结构：`page.tsx + 同名 .scss + components/ 子组件目录`（如 `creation/`）
- `(core-page)/` 路由组存放无框架页面：`error.tsx`、`loading.tsx`、`not-found.tsx`、`loginCallback`
- 多子页板块用 `layout.tsx` 承载共享框架（如 `personInfo/layout.tsx` + personInfoFrame + Aside/Header），子页面（invite/messages/vip）只写内容区
- 首页 `app/page.tsx` 承载 AI 输入入口，通过 `useCreationEditStore` 携带菜单/描述/参考图跳转创作页

## SSE 数据流

```
sseClient.ts（fetch 流解析、重连退避、心跳、Last-Event-ID）
  → useSSE（连接生命周期管理、响应式 reconnecting/retryCount）
    → useChatSSE / useCreationSSE（业务消息状态机、更新 store/列表）
      → 页面组件（submitCreation/regenerate/retry 等语义化方法）
```

## Utils 与 Constants

- `messageManager`：全局轻提示单例（去重窗口 1500ms、最多 5 条、未初始化时暂存 sessionStorage）
- `requestQueue`：同 URL 请求去重取消
- `timeUtils.formatDate/formatTime`：时间格式化唯一入口（兼容字符串/毫秒/秒级时间戳，Auto 模式输出"刚刚/N分钟前"等）
- `fileUtils.formatFileSize`：文件大小换算唯一入口
- `encrypt`（jsencrypt）、`imageBake`（图片处理）、`sseClient`
- `constants/assets.ts`：`DEFAULT_ICONS` 等 lucide 图标映射；`constants/creationModel.ts`：创作模式常量
