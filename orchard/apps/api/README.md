# 果园 API（FastAPI）

## 本地运行

```bash
cd orchard/apps/api
uv sync
cp .env.example .env
uv run uvicorn app.main:app --reload --port 8000
```

- 健康检查：`GET http://localhost:8000/api/health`
- OpenAPI：`http://localhost:8000/docs`
- 测试：`uv run pytest`

当前骨架只有健康检查；数据库、Redis、认证、业务模块按 `docs/架构/果园系统架构.md` 逐步接入。

## 目录约定

```text
apps/api/
├── app/
│   ├── core/          # 配置、安全、依赖、异常、分页
│   ├── db/            # engine、session、base
│   ├── modules/       # 业务模块（router/service/schemas/models/repo）
│   ├── routers/       # 跨模块路由（health）
│   ├── worker/        # ARQ 任务（待建）
│   ├── scheduler/     # APScheduler 定时任务（待建）
│   └── main.py
├── tests/
├── alembic/           # 待建
├── pyproject.toml
└── .env.example
```

## 约束

- 路由层薄：只做参数校验、权限、调用 service；不直接写 SQL。
- 业务状态写 PostgreSQL；Redis 只做缓存、会话、队列、幂等锁。
- 金额用 `Decimal`，重量用 `Decimal`，禁止 float；库表用 `NUMERIC(12,2)` / `NUMERIC(12,3)`。
- 库存必须走流水 `stock_txn`，不允许直接改余额；溯源事件只追加不修改。
- API 前缀：`/api/admin/*`、`/api/h5/*`、`/api/public/*`；统一信封 `{success, code, data, msg}`。
- 所有写操作记录审计；支付回调必须验签 + 幂等。

> AI生成
