# apps/api AGENTS（后端约束）

约束范围：本目录。继承 [orchard/AGENTS.md](../../AGENTS.md) 全局红线（密钥/数据契约/雪花 id/统一信封/文档流程）；本文件与其冲突时以本文件为准。

## 技术栈

FastAPI + Python 3.12 + SQLAlchemy 2 async + asyncpg + Alembic + Pydantic v2；PostgreSQL 17、Redis 7、ARQ、APScheduler；密码散列固定 Argon2id（argon2-cffi，参数取库默认，无配置旋钮）。

## 硬性规则

1. **模块化单体**：`app/modules/<module>/{router,service,schemas,models,repo}.py`；router 薄，service 厚，不直接在 router 写 SQL，router 不写 try/except（异常由全局 handler 收敛为信封）。
   - 1a. **路由归属**：`app/routers/` 只放运维探针（health/ready）；业务接口一律在 `modules/<module>/router.py` 注册，新增业务不往 `routers/` 加文件。
   - 1b. **事务约定**：统一用 `db/session.py` 的 `get_session`（commit-on-success）——路由正常返回自动 commit，任何异常自动 rollback；service 层不自行 commit/rollback，多步写操作在同一会话内完成。
   - 1c. **请求上下文**：请求 ID 由中间件写入 `core/context.py` 的 `request_id_var`，日志/异常/业务统一从 `core.context` 读取（`get_request_id()`），禁止从 middleware import。
   - 1d. **生命周期**：数据库连接池经 `engine_lifespan` 挂在 FastAPI lifespan 创建/释放；日志初始化在 lifespan startup；不在模块 import 时做有副作用的全局操作。
   - 1e. **id 细则**：业务模型声明 `__snowflake_module__ = SnowflakeModule.XXX` 自动生成主键；新实体先在枚举追加成员（大类按 10/20/30… 错开），未注册模块不生成主键（fail fast）。仅令牌/溯源码/核销码等防猜测场景才另用随机码。
   - 1f. **错误码/权限码**：BizError 的 code 一律取 `core/error_codes.py` 常量（1000 通用/1100 认证/1200 主数据/2000 决策辅助…），禁止魔法数字；权限码取 `core/permissions.py`（`module:action`，`"*"` 超管通配），新接口用 `Depends(require_permission(...))` 挂码。
2. **信封实现**：`/api/admin/*`、`/api/h5/*`、`/api/public/*` 统一信封；写操作支持 `Idempotency-Key`；订单/支付/库存扣减必须幂等。
3. **库存流水**：余额只能由 `stock_lot` / `stock_txn` / `material_txn` 汇总，禁止直接 UPDATE 余额；盘点差异走调整流水。
4. **溯源不可变**：`trace_event` 只追加不修改；公开接口字段白名单，不暴露成本/员工电话。
5. **支付**：回调验签 + 金额核对 + 重复通知幂等；退款走原路。
6. **权限**：员工 RBAC（`module:action`），H5 会员只访问自己的数据；工人只看自己的任务。
7. **日志**：loguru 统一（`core/logging.py`：控制台 + 按天分目录文件 + 7 天批次压缩归档）；异常日志 `diagnose=False`，不打印密钥/完整敏感数据。

## 常用命令

```bash
cd apps/api
uv sync
uv run uvicorn app.main:app --reload --port 8000
uv run pytest
uv run ruff check .
uv run mypy app
# 迁移与 seed（.env 需配 DATABASE_URL）
uv run alembic upgrade head
uv run alembic revision -m "说明"
uv run python -m app.modules.auth.seed
```

## 完成前检查

- `uv run pytest` / `uv run ruff check .` / `uv run mypy app` 全部通过。
- 迁移与模型一致：改模型必须补迁移；`uv run alembic upgrade head --sql` 能渲染（有库时 `upgrade head` 实际执行）。
- 新增接口有 schema/权限/错误码；写操作有审计。
- 金额/重量没有 float；库存没有直接改余额。
- `docs/架构/数据模型.md` 的表/接口与实际代码一致。

> AI生成
