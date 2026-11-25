# xm-pro 开发规范 v1.1

> 决策依据：`docs/decides/dev-spec-options.md`（40 项已确认：38 项按推荐 + 2 项由使用者指定：4.1 统一信封、5.4 ahooks useRequest）。
> 本文件是所有代码实现的前置约束；修改规范需更新版本号并同步 `AGENTS.md`。
> v1.1（2026-11-20）：docs 重组为 `core/`（规范）+ `decides/`（决策）分管；CI 基线由 Jenkins 切换为 GitHub Actions；数据库基线切换为 PG 为主；部署细节移交 `docs/deploy.md`。

---

## 1. 项目结构

### 1.1 Monorepo 布局

```
xm-pro/
├── apps/
│   ├── web/              # Next.js 门户与工具前端
│   └── server/            # FastAPI 主服务
├── packages/
│   └── extractor/         # 无依赖页面抽取函数（插件与 browser-worker 共用，只写一份）
├── docs/                  # 开发规范、决策记录
├── extension/             # 浏览器插件（规划中）
└── infra/                 # docker-compose / Caddy / Jenkinsfile（实施时创建）
```

### 1.2 前端目录（features 模式）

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

### 1.3 后端目录（modules 模式）

```
apps/server/app/
├── core/                  # config.py / security.py / deps.py / exceptions.py
├── db/                    # engine.py / base.py
├── modules/
│   └── <tool>/            # router.py / service.py / schemas.py / models.py / repo.py(可选)
├── routers/               # 横切路由：health.py、auth.py
└── utils/
```

---

## 2. 命名规范

| 对象         | 规则                                                                                                           | 示例                       |
| ------------ | -------------------------------------------------------------------------------------------------------------- | -------------------------- |
| 前端组件文件 | PascalCase.tsx                                                                                                 | `PriceCard.tsx`            |
| 前端其余文件 | camelCase.ts，hooks 以 use 开头                                                                                | `usePriceList.ts`          |
| 样式文件     | 与组件同名 module.scss                                                                                         | `PriceCard.module.scss`    |
| SCSS 类名    | BEM：`block__element--modifier`，嵌套 ≤ 3 层                                                                   | `.price-card__tag--active` |
| Python       | PEP8：模块 snake_case、类 PascalCase、常量 UPPER_SNAKE、测试 `test_<模块>.py`                                  |                            |
| 数据库       | 库/表/列全 snake_case；表名**单数**、无前缀；布尔列 `is_xxx`；每表必有 `id`/`created_at`/`updated_at`；utf8mb4 | `price_item`               |
| API 路径     | `/api/<模块>/<资源复数>`，kebab-case，不加版本前缀                                                             | `/api/price/items`         |
| TS 枚举      | `as const` 对象 + 联合类型；**禁用 TS enum**                                                                   | 见下                       |
| TS 类型      | PascalCase，禁 `I` 前缀                                                                                        | `PriceItem`                |

```ts
// 枚举标准写法
const Platform = { JD: "jd", TaoBao: "taobao", PDD: "pdd" } as const;
type Platform = (typeof Platform)[keyof typeof Platform];
```

---

## 3. Git 规范

- **提交信息**：Conventional Commits，`type(scope): 中文描述`
  - type：`feat fix docs style refactor perf test build ci chore revert`
  - scope 取值：`web server extractor extension infra`
  - 示例：`feat(price): 商品价格列表接口`
- **分支**：短命功能分支 `feat/<主题>`（如 `feat/price-list`），PR 自合并；main 随时可部署
- **合并**：squash merge，main 保持线性
- **提交前**：lint + test 必须通过（pre-commit 钩子强制）
- **版本**：semver tag（v0.x 阶段）+ 手写 `CHANGELOG.md`（按版本列 feat/fix）

---

## 4. 后端接口规范

### 4.1 统一信封（v1.0 确定）

所有业务接口返回统一信封；仅 `/api/health` 豁免（运维探活直判）。

```json
{ "success": true, "code": 200, "data": { "list": [], "total": 0 }, "msg": "操作成功" }
```

- `success`：boolean，与 `code == 200` 等价；前端统一按它分支
- `data`：业务数据，无数据为 `null`；分页固定 `{ list, total, page, page_size }`
- `msg`：人读信息；成功默认"操作成功"，失败为可直接 toast 的描述

HTTP 状态码映射：

| 场景         | HTTP | code                                        |
| ------------ | ---- | ------------------------------------------- |
| 成功         | 200  | 200                                         |
| 业务错误     | 200  | 1001+                                       |
| 未登录/过期  | 401  | 401                                         |
| 参数校验失败 | 400  | 400                                         |
| 未捕获异常   | 500  | 500（msg 固定"服务器内部错误"，详情进日志） |

### 4.2 实现约定

```python
# core/exceptions.py
class BizException(Exception):
    def __init__(self, code: int, msg: str):
        self.code, self.msg = code, msg

# schemas 侧：泛型信封，路由标注 response_model=Envelope[XxxOut]
class Envelope(BaseModel, Generic[T]):
    success: bool = True
    code: int = 200
    data: T | None = None
    msg: str = "操作成功"

def ok(data: Any = None, msg: str = "操作成功") -> dict:
    return {"success": True, "code": 200, "data": data, "msg": msg}
```

- 全局 exception_handler：BizException → HTTP 200 信封；HTTPException(401) → 401 信封；兜底 → 500 信封 + loguru 记录堆栈
- 所有路由声明 `response_model=Envelope[XxxOut]`，保证 OpenAPI/前端类型端到端准确

### 4.3 其他约定

- **错误码**：见附录 A；新工具先申请 100 段位再写代码
- **分页**：`page`（默认 1）+ `page_size`（默认 20，上限 100）→ `{list, total, page, page_size}`
- **Schema 命名**：`XxxCreate` / `XxxUpdate` / `XxxOut`，一律标注返回类型
- **分层**：router 薄（参数解析 + 调 service）、service 厚（业务 + 事务边界）；repo 可选，简单 CRUD 直接写 SQLAlchemy
- **主键**：自增 BIGINT
- **请求日志**：中间件生成 request_id（响应头返回）+ 记录 method/path/status/耗时（loguru）

---

## 5. 前端组件规范

### 5.1 组件定义

函数组件；`export function Xxx()` 具名导出（`app/` 的 page/layout 按 Next 惯例 default）；props 用 `interface XxxProps`；禁 `React.FC`。

### 5.2 "use client" 规则（初始化踩坑结论，必须遵守）

凡渲染 antd 组件树的页面/组件一律 `"use client"`。原因：antd v6 的 `Typography` 等"运行时挂属性"型组件在 RSC 代理下为 `undefined`，Server Component 预渲染直接崩溃。Server Component 仅用于纯静态壳层。

### 5.3 请求层

- `lib/request.ts`：基于 openapi-fetch 封装 —— 解包统一信封（成功返回 `data`）、`success=false` 抛 `BizError(code, msg)`、HTTP 401 跳登录、500/网络错误统一 toast
- `features/<tool>/services.ts`：类型化服务函数（`fetchPriceList` 等）；hooks 与组件不直接写请求细节

### 5.4 数据 hooks（v1.0 确定：ahooks useRequest）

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

### 5.5 antd 红线

- `message` / `Modal.confirm` / `notification` 一律经 `App.useApp()` 取用（根布局包 `<AntdApp>`）；禁用静态方法
- 主题只改 ConfigProvider token（`theme/`）；**禁止 SCSS 覆盖 antd 内部类名**
- 表单用 Form instance 受控，不操作 DOM

### 5.6 SCSS / 图表 / 图标

- CSS Modules；颜色/间距/圆角统一 `styles/_variables.scss`；全局样式仅 `globals.scss`；嵌套 ≤ 3 层
- ECharts：统一薄封装 `<Chart option={...} />`；option 写成纯函数 `buildXxxOption(data)` 放 feature 内，可单测
- 图标：仅 lucide-react（尺寸 16/20），不混用 @ant-design/icons

---

## 6. 代码质量与工具链

| 工具       | 配置要点                                                                                                    |
| ---------- | ----------------------------------------------------------------------------------------------------------- |
| Prettier   | printWidth 100、double quotes、semi                                                                         |
| ESLint     | next/core-web-vitals + `simple-import-sort`（第三方 → @别名 → 相对路径）+ 禁 `any`                          |
| TS         | strict + `noUncheckedIndexedAccess`；`as` 断言必须注释原因                                                  |
| lefthook   | pre-commit：staged 文件跑 eslint/prettier/ruff；commit-msg：commitlint                                      |
| commitlint | `@commitlint/config-conventional`                                                                           |
| ruff       | line-length 100，规则 E/F/I/UP/B（已配置）                                                                  |
| mypy       | 基础档，CI 运行                                                                                             |
| 测试       | 后端：pytest（TestClient + SQLite 内存）；前端：Vitest 只测纯逻辑（option 工厂/工具函数）；覆盖率不设硬指标 |

---

## 7. 环境与运行时

- **env**：`.env` gitignore + `.env.example` 提交；后端 pydantic-settings；前端仅非敏感值 `NEXT_PUBLIC_`；密钥只存服务器 .env / Jenkins credentials
- **时间**：DB 存 UTC、API 传 ISO 8601、前端 dayjs 转本地展示（统一 dayjs，不引 date-fns）
- **状态边界**：请求态 = useRequest；客户端 UI 状态先 `useState`，跨组件树共享再加 Zustand
- **i18n**：仅中文，不引入 i18n 框架

---

## 8. CI/CD 与运维

> 细节正本：`docs/deploy.md`（compose/Caddy/Actions/部署脚本/备份恢复）。本节只保留原则。

- **门禁**：GitHub Actions lint（ruff + eslint）→ test（pytest，testcontainers 真 PG）→ build web；任一步失败终止，禁止合入 main
- **部署**：服务器本机构建镜像（`NODE_OPTIONS=--max-old-space-size=1024` 限内存），compose 编排 + Caddy 反代，部署脚本固定顺序执行
- **迁移**：新容器启动前执行 `alembic upgrade head`；迁移文件 autogenerate 后必须人工审查再提交
- **备份**：每日自动备份（PG pg_dump 为主）→ 本地 14 天 + 异机；每季度恢复演练
- **依赖更新**：关闭自动更新，手动月度批量升级 + 全量测试

---

## 9. 文档与协作

- 规范：本文档（`docs/core/development.md`）+ 根 `AGENTS.md`（AI 协作约束入口）；部署相关见 `docs/deploy.md`
- 决策记录：`docs/decides/` 目录，每条决策一个编号文件（背景/决定/理由/影响），与选项清单（`dev-spec-options.md`）同处一室
- IDE：提交 `.vscode/settings.json`（保存即格式化）+ `extensions.json`
- CHANGELOG：随版本 tag 手写更新

---

## 附录 A：错误码登记表

| 段位      | 模块         | 已分配              |
| --------- | ------------ | ------------------- |
| 1000      | 通用业务错误 | 1000 未细分业务错误 |
| 1001–1099 | 认证与账号   | （按需登记）        |
| 1101–1199 | 比价工具     | （按需登记）        |

> 新增工具：在规范中申请下一个 100 段位，登记后使用。
