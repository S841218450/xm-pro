# xm-pro 开发规范 · 后端

> 适用范围：`apps/server`。共用约定（命名 / Git / 环境与运行时 / CI 门禁）见 [shared.md](shared.md)；前端见 [frontend.md](frontend.md)。

---

## 1. 目录结构（modules 模式）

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

## 2. 接口规范

### 2.1 统一信封（v1.0 确定）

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

### 2.2 实现约定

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

### 2.3 其他约定

- **错误码**：见附录 A；新工具先申请 100 段位再写代码
- **分页**：`page`（默认 1）+ `page_size`（默认 20，上限 100）→ `{list, total, page, page_size}`
- **Schema 命名**：`XxxCreate` / `XxxUpdate` / `XxxOut`，一律标注返回类型
- **分层**：router 薄（参数解析 + 调 service）、service 厚（业务 + 事务边界）；repo 可选，简单 CRUD 直接写 SQLAlchemy
- **主键**：自增 BIGINT
- **请求日志**：中间件生成 request_id（响应头返回）+ 记录 method/path/status/耗时（loguru）

---

## 3. 后端工具链

| 工具 | 配置要点                                                                                     |
| ---- | -------------------------------------------------------------------------------------------- |
| ruff | line-length 100，规则 E/F/I/UP/B（已配置）                                                    |
| mypy | 基础档，CI 运行                                                                               |
| 测试 | pytest：API 集成测试（TestClient + SQLite 内存）+ service 单测；覆盖率不设硬指标             |

---

## 附录 A：错误码登记表

| 段位      | 模块         | 已分配              |
| --------- | ------------ | ------------------- |
| 1000      | 通用业务错误 | 1000 未细分业务错误 |
| 1001–1099 | 认证与账号   | （按需登记）        |
| 1101–1199 | 比价工具     | （按需登记）        |

> 新增工具：在规范中申请下一个 100 段位，登记后使用。
