# orchard AGENTS

果园项目 AI 协作约束。与根目录 xm-pro 的规范冲突时，本项目内以本文件为准；通用工程习惯可参考 xm-pro。

## 技术栈

- 后端：FastAPI + Python 3.12 + SQLAlchemy 2 async + asyncpg + Alembic + Pydantic v2
- 数据：PostgreSQL 17、Redis 7、ARQ、APScheduler
- PC：React 19 + Vite + TypeScript + Arco Design 2.66 + lucide-react + ECharts + SCSS Modules
- H5：React 19 + Vite + TypeScript + antd-mobile 5.43 + lucide-react + SCSS Modules
- 文件：OSS/R2 签名 URL；不在前端放密钥

## 硬性规则

1. **模块化单体**：`apps/api/app/modules/<module>/{router,service,schemas,models,repo}.py`；router 薄，service 厚，不直接在 router 写 SQL。
2. **统一信封**：`/api/admin/*`、`/api/h5/*`、`/api/public/*` 返回 `{success, code, data, msg}`；`/api/health` 豁免；分页 `{list,total,page,page_size}`。
3. **金额/重量**：`Decimal` + `NUMERIC(12,2)` / `NUMERIC(12,3)`；禁止 float。
4. **库存流水**：库存余额只能由 `stock_lot` / `stock_txn` / `material_txn` 汇总，禁止直接 UPDATE 余额；盘点差异走调整流水。
5. **溯源不可变**：`trace_event` 只追加不修改；公开页字段白名单，不暴露成本/员工电话。
6. **订单/支付幂等**：订单创建、支付回调、库存扣减必须带幂等键；支付回调验签 + 金额核对。
7. **权限**：员工 RBAC（`module:action`），H5 会员只访问自己的数据；工人只看自己的任务。
8. **图标**：应用图标只用 `lucide-react`（16/20）；业务代码不 import `@arco-design/web-react/icon` 或 `antd-mobile-icons`。
9. **PC 组件**：Arco Design + `react-19-adapter`；主题用 ConfigProvider theme/CSS 变量；不覆盖 `.arco-*` 内部类名。
10. **H5 组件**：antd-mobile；移动优先、安全区、图片懒加载；不把 Arco 桌面组件塞进 H5。
11. **文件**：图片/报告走 OSS 预签名；服务器不存大图。
12. **范围控制**：首版不做 IoT、多租户 SaaS、复杂成本分摊；新增模块先更新 `docs/架构/果园系统架构.md` 和 `docs/需求/功能清单.md`。

## 常用命令

```bash
cd apps/api
uv sync
uv run uvicorn app.main:app --reload --port 8000
uv run pytest
uv run ruff check .
```

## 完成前检查

- `uv run pytest` 通过；`uv run ruff check .` 通过。
- 新增接口有 schema/权限/错误码；写操作有审计。
- 金额/重量没有 float；库存没有直接改余额。
- 文档中的模块/表/接口与实际代码一致。
- 没有把密钥、OSS 私钥、支付证书写进仓库。

> AI生成
