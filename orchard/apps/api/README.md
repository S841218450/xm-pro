# 果园 API（FastAPI）

## 本地运行

```bash
cd orchard/apps/api
cp .env.example .env        # 首次：按需改 PG_*/REDIS_URL/JWT_SECRET
bash scripts/start.sh       # 依赖同步 → 环境自检 → 迁移 + 幂等 seed → uvicorn
```

`start.sh` 顺序：`uv sync --frozen` → `scripts/start_preflight.py`（配置红线 + PostgreSQL/Redis 探活）→ `alembic upgrade head` → `auth` / `decision` seed → `uvicorn`。
参数：`--skip-migrate`、`--skip-seed`、`--reload` / `--no-reload`（默认 `APP_ENV=dev` 开）、`--host` / `--port`，`--` 之后透传 uvicorn。
`APP_ENV=production` 且 `JWT_SECRET` 仍为默认/短于 32 位时自检直接拒绝启动。

等价手动方式：

```bash
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
```

- 健康检查：`GET http://localhost:8000/api/health`
- OpenAPI：`http://localhost:8000/docs`
- 检查：`uv run pytest` / `uv run ruff check .` / `uv run mypy app`

## 数据库迁移与初始化

```bash
uv run alembic upgrade head                 # 应用迁移（需 .env 中 PG_* 可连）
uv run alembic revision -m "说明"            # 新增迁移（改完模型后）
uv run alembic upgrade head --sql            # 离线渲染 SQL（无需连库，CI/审查用）
uv run python -m app.modules.auth.seed       # 内置角色 + 超管账号（幂等，可重复跑）
uv run python -m app.modules.decision.seed   # 初始采集计划（幂等，同名计划跳过）
```

- 迁移文件在 `migrations/versions/`；`migrations/env.py` 从 `app.core.config.settings` 取连接串、从 `app.db.models` 取 metadata。
- 新增/改动模型后必须同步 `app/db/models.py` 的 import 与迁移，否则会漏表。

## 已就绪

基础设施：统一信封、全局异常处理、请求 ID + 访问日志（loguru 接管 uvicorn）、CORS、分页工具、数据库引擎/会话/基类、雪花 ID。

业务模块：

- `auth`：员工登录（JWT）、`/me`、登出；RBAC 权限依赖 `require_permission`；内置角色/超管 seed。
- `masterdata`：果园/地块/品种/员工/客户 CRUD（软删、名称唯一、按果园过滤）。
- `production`：2026-12-17 简化版——生产计划、农事排产、巡园/病虫害、用药/施肥记录（`/api/admin/production/*`）。

## 目录约定

```text
apps/api/
├── app/
│   ├── core/          # config / context / logging / middleware / exceptions / response / pagination / snowflake / error_codes / permissions / utils
│   ├── db/            # engine（lifespan）/ session（commit-on-success）/ base（雪花主键 mixin）/ models（模型注册入口）
│   ├── modules/       # 业务模块（router/service/schemas/models/repo）
│   │   ├── auth/      # 员工登录、RBAC、seed
│   │   └── masterdata/# 果园、地块、品种
│   ├── routers/       # 仅运维探针（health）；业务路由一律进 modules/
│   ├── worker/        # ARQ 任务（待建）
│   ├── scheduler/     # APScheduler 定时任务（待建）
│   └── main.py        # 应用工厂：lifespan/中间件/异常/路由装配
├── migrations/        # Alembic（env.py + versions/）
├── tests/             # conftest（内存 SQLite + get_session 覆盖）+ 各模块用例
├── pyproject.toml
└── .env.example       # 配置项含日志、请求头、JWT、seed 账号
```

## 接口约定

- 前缀：`/api/admin/*`（员工，需登录 + RBAC）、`/api/h5/*`（会员）、`/api/public/*`（游客）、`/api/health`（探活）。
- 统一信封 `{success, code, data, msg}`；分页 `{list, total, page, page_size}`。
- 认证：`POST /api/admin/auth/login` 换 JWT（Bearer）；失败返回业务码（HTTP 200 信封）；令牌缺失/失效 HTTP 401 / code 1102。
- **错误码注册表**：`app/core/http/error_codes.py`（1000 通用 / 1100 认证 / 1200 主数据 / …），BizError 的 code 一律取常量。
- **权限码注册表**：`app/core/permissions.py`（`module:action`，`"*"` 超管通配）；新接口用 `Depends(require_permission(...))` 挂码，不写裸字符串。
- 未预期错误 HTTP 500 / code 1000；参数校验失败 code 1001。

## 约束

- **id 规范**：主键默认用模块前缀雪花 id（`core/snowflake.py`，String(32)，时间有序，不用自增/UUID）；业务模型声明 `__snowflake_module__` 自动生成；新实体先在 `SnowflakeModule` 枚举登记；防猜测场景（令牌/溯源码/核销码）才另用随机码，`SNOWFLAKE_SEQ_MODE=rand` 可整体随机起点。
- 路由层薄：只做参数校验、权限、调用 service；不直接写 SQL，不 try/except（异常由全局 handler 收敛）。
- 事务：`get_session` commit-on-success——路由正常返回自动 commit，任何异常自动 rollback；service 不自行 commit/rollback。
- 路由归属：`routers/` 只放运维探针（health/ready）；业务接口一律在 `modules/<module>/router.py` 注册。
- 请求 ID：中间件写入 `core/http/context.request_id_var`，日志/异常/业务统一从 `core/http/context` 读取，不依赖 middleware。
- 生命周期：数据库连接池在 FastAPI lifespan 中创建/释放（`engine_lifespan`）；日志初始化亦在 lifespan startup。
- 业务状态写 PostgreSQL；Redis 只做缓存、会话、队列、幂等锁。
- 金额/重量/面积用 `Decimal`，禁止 float；库表用 `NUMERIC(12,2)` / `NUMERIC(12,3)` / `NUMERIC(10,2)`（面积）。
- 库存必须走流水 `stock_txn`，不允许直接改余额；溯源事件只追加不修改。
- 写操作带 `Idempotency-Key`；请求日志/响应头统一携带 `X-Request-Id` 便于前后端联调。
- 所有写操作记录审计（审计表待建，登录审计随 system 模块接入）；支付回调必须验签 + 幂等。

> AI生成