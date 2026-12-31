# Orchard API 代码审查报告

| 项目 | 内容 |
|---|---|
| 审查对象 | `/Users/mac/Desktop/project/xm-pro/orchard/apps/api`（git 仓库 `xm-pro` 子目录） |
| 审查模式 | ocr 委托模式（delegation）——ocr 负责文件筛选与规则解析，模型分析由宿主 agent 完成 |
| 工具版本 | open-code-review v1.15.1（`ocr`） |
| 审查范围 | `app/` 下 198 个文件、12874 行（排除 `tests/`、`migrations/`、`.temp/`、`.mimosa/`） |
| 规则来源 | ocr Python 系统规则 + 仓库 [AGENTS.md](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/AGENTS.md) 硬性约束 |
| 审查日期 | 2026-12-25 |
| 修改代码 | 无（只读审查） |

---

## 一、总体结论

分层与工程约束执行得相当扎实：router 薄、service 只 `flush` 不 `commit`、repo 无业务逻辑；金额/重量统一 `Decimal`；`ensure_farm_scope` + 1106 口径覆盖列表与详情；采集侧的超时、封禁识别（401/403/429/503）、`Retry-After`、冷却升级、落库指纹幂等都有实现。单测覆盖了主要路径。

但**四个横向机制存在确定性缺陷**，影响面是"全站"而不是某个接口：

1. **事务"响应前提交"机制实际没有生效**——87 条业务路由全部是普通 `APIRoute`，提交发生在响应发出之后，提交失败时客户端已经收到 success 信封（静默丢数据）。
2. **限流/幂等中间件位于 CORS 与请求上下文之外**，且直接用 Redis 但无降级——Redis 一抖，全站返裸 500（非统一信封），429 还丢 CORS 头。
3. **队列 `claim` 的 UPDATE 只按 id 定位**，多 worker 下同一 `job_run` 会被两个 worker 同时执行，`scope_key` 串行保证被击穿。
4. **采集 URL 完全由用户参数直控且跟随跳转**，没有 scheme/host 校验与内网拦截（SSRF 红线缺口）。

---

## 二、必须优先处理（Critical / High）

### 1. Critical · 事务预提交机制失效，提交失败仍回 success

- 位置：[main.py:56](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/main.py#L56)、[routing.py:22-50](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/core/http/routing.py#L22-L50)、[session.py:23-24](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/db/session.py#L23-L24)
- 证据：

```python
app.router.route_class = CommitOnSuccessRoute   # main.py:56，注释写着"必须在 include_router 之前设置"
...
session = getattr(request.state, "db_session", None)   # routing.py:30 —— 只有走 CommitOnSuccessRoute 才执行
```

实测（`apps/api/.venv` 内遍历真实 app，未改任何文件）：

```
effective contexts: 87
Counter({'APIRoute': 87})
is CommitOnSuccessRoute: 0
```

FastAPI 0.165 对 `include_router` 使用 `_IncludedRouter` 懒包装，路由对象仍是各 `APIRouter` 自己创建的 `APIRoute`，**app 级 `route_class` 不会下发到已 include 的路由**。因此 `routing.py` 的整段机制是死代码，commit 退回 `get_session` 的 `yield` 之后（Starlette 0.106+ 在响应发出后执行依赖收尾）。
- 影响：提交失败（连接中断、约束冲突、序列化失败）时客户端已拿到 `success=true`，数据实际未落库；`routing.py` 注释里承诺的"`status_code >= 400` 不提交"也未实现——`session.py:23-24` 是无条件 commit。
- 建议：在 `create_app()` 里用 `app.router.route_class` 之前，改为给每个 `APIRouter(..., route_class=CommitOnSuccessRoute)` 显式传类；或在 `include_router` 前对子路由统一替换 `route.__class__`；同时给 `get_session` 补状态码判断（`request.state.response_status`）。

### 2. High · 采集抓取存在 SSRF，`follow_redirects=True` 放大

- 位置：[http_fetcher.py:96-100](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/execution/http_fetcher.py#L96-L100)、参数入口 [gov/spec.py:13](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/collectors/gov/spec.py#L13)
- 证据：

```python
async with httpx.AsyncClient(timeout=self._timeout, follow_redirects=True, transport=self._transport) as client:
    response = await client.request(target.method, target.url, headers=headers, content=content)
```

`sites` / `list_urls` 等字段由子任务 params 直填，全仓无 `ip_address`/`is_private`/host 白名单校验；`nynct.gxzf.gov.cn` 这类默认值只是缺省，用户可以改成 `http://169.254.169.254/...` 或内网段。
- 影响：API 服务器替调用者访问内网/元数据服务；302 跳转同样被跟随，事后加白名单也会被绕过。触发前提是具备 `decision:write`（当前仅超管），属"高权限误配/被劫持后横向"风险，但违反了 AGENTS 的"只抓公开页面"红线。
- 建议：`fetch()` 入口解析 URL——只允许 `http/https`，解析后的 IP 拒绝私网/回环/链路本地；关闭 `follow_redirects` 或对每跳复检。

### 3. High · refresh token 轮换非原子、无重用检测

- 位置：[session_store.py:124-129](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/core/session_store.py#L124-L129)、调用侧 [auth/service.py:99](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/auth/service.py#L99)
- 证据：

```python
async def rotate(store: SessionStore, old_token: str, user_id: str) -> str:
    await store.revoke(old_token)          # ①
    new_token = new_refresh_token()        # ②
    await store.save(new_token, user_id, settings.refresh_token_expire_days * 86400)  # ③
```

`get → revoke → save` 三步无 `WATCH`/Lua 保护，Redis 版与内存版都是先读后写。
- 影响：并发续期（多标签页、前端重试）时两次调用都通过 `store.get`，最终存下两条有效会话链；旧 token 被重放只返回 401，**不吊销该会话族**，泄露者仍可凭自己换出的新 token 长期在线且无痕迹。
- 建议：用 Lua/`WATCH` 做原子 compare-and-swap；保存 token 家族 id，检测到已轮换 token 重放时吊销整族。

### 4. High · `delete_task` 必然触发外键错误（PG 上返回 500）

- 位置：[task.py:88-91](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/production/service/task.py#L88-L91)、外键定义 [20261218_d7e1f3a5b9c2 迁移](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/migrations/versions/20261218_d7e1f3a5b9c2_task_report.py#L65-L67)
- 证据：

```python
async def delete_task(session, user, task_id) -> None:
    task = await get_task(session, user, task_id)
    await session.delete(task)
    await session.flush()
```

`task_report.task_id` 与 `work_record.task_id` 都有 FK 且无 `ON DELETE`。
- 影响：删除任何已上报/已记工的任务 → `IntegrityError` → 全局 handler 返 500/1000，用户看到"服务器内部错误"。单测走 SQLite 且未开 `PRAGMA foreign_keys`，测不出来。
- 建议：按业务语义选择软删（`deleted_at`）或先校验并给出明确错误码；若确需级联，用 `ON DELETE CASCADE` 并在迁移里显式声明。

### 5. High · 队列 `claim` 的 UPDATE 只按 id 定位，多 worker 会双执行

- 位置：[queue.py:108-120](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/system/queue.py#L108-L120)
- 证据：

```python
claim_stmt = (
    update(JobRun)
    .where(JobRun.id == stmt.scalar_subquery())   # 只比 id，没再校验 status=pending
    .values(status=JOB_RUNNING, ..., attempts=JobRun.attempts + 1)
    .returning(JobRun.id, ...)
)
```

候选子查询在各自的 READ COMMITTED 快照里都选中同一行；第二个事务阻塞后按新行版本重判 `id` 条件仍成立。
- 影响：同一 `job_run` 被两个 worker 同时执行 → 同源站点并发抓取、raw 重复写入、`scope_key` 串行与 `max_concurrent` 上限同时失效。
- 建议：`UPDATE ... WHERE id = :id AND status = 'pending'`，或以 `FOR UPDATE SKIP LOCKED` 选行；`returning` 为空即视为未领到。

### 6. High · `/api/mobile/*` 写接口无权限码，数据范围也未按"本人任务"

- 位置：[mobile/router.py:34-53](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/mobile/router.py#L34-L53)、[mobile/service.py:52-56](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/mobile/service.py#L52-L56)
- 证据：

```python
async def report_task(task_id: str, payload: TaskReportIn, session: SessionDep, user: CurrentUser):
    report, task, assets = await production_service.report_task(session, user, task_id, payload)
```

只挂 `CurrentUser`，无 `require_permission(PRODUCTION_WRITE)`；`get_home` 用 `scoped_farm_id` 过滤，`mine_assignee` 只参与排序（`repo.list_open_tasks`）。
- 影响：`sales` / `finance` / `warehouse` / `worker` 这些权限为空的角色仍可上报任意任务、写用药/施肥台账；`worker`（seed 备注"只看自己的任务"）能看到全园任务列表。
- 建议：若 `/mobile` 定位为"任意登录员工可上报"，请在 AGENTS 里登记为例外并至少校验 `task.assignee_id == user.employee_id`；否则补权限码。

### 7. High · worker 续租无异常保护，租约到期导致任务重复执行

- 位置：[consumer.py:136-146](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/worker/consumer.py#L136-L146)、[consumer.py:100](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/worker/consumer.py#L100)
- 证据：

```python
async with self.session_factory() as session:
    renewed = await queue.renew(...)          # 循环内无 try/except
...
task = asyncio.create_task(self._run_with_renewal(run))   # 句柄只挂 done_callback
```

- 影响：一次 PG 抖动即让续租循环静默退出，`lease_expires_at` 到期后被 `reap` 放回 pending，另一 worker 并发执行同一采集任务；同时 handler 异常被 `finally` 覆盖，只剩 "Task exception was never retrieved"，loguru 无记录。
- 建议：续租循环内捕获异常并重试；`create_task` 结果显式 `await` 或加 `add_done_callback` 记录异常。

---

## 三、中危问题（按模块）

### 3.1 core / 入口层

| # | 定位 | 问题 | 影响 |
|---|---|---|---|
| 1 | [rate_limit.py:89-95](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/core/http/rate_limit.py#L89-L95) | 最外层中间件直接调 Redis，无 fail-open | Redis 超时/宕机 → 所有请求裸 500（非统一信封、无 request_id），`rate_limit_enabled` 默认 True |
| 2 | [main.py:70-74](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/main.py#L70-L74) | 限流/幂等中间件后加（更外层），CORS/RequestContext 在内层 | 429/1008 响应缺 CORS 头与 `X-Request-Id`，浏览器显示为 CORS 错误，前端读不到 code/retry-after |
| 3 | [idempotency.py:117-120](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/core/http/idempotency.py#L117-L120) | 幂等键只含 method+path+key，不含 query | 同一 key 不同 query（`?force=`/`?farm_id=`）会回放另一个资源的响应 |
| 4 | [idempotency.py:149-169](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/core/http/idempotency.py#L149-L169) | 先释放锁再写缓存，锁 TTL 30s | 释放到写缓存之间、或 handler 超 30s，同 key 并发会重复执行写操作 |
| 5 | [rate_limit.py:30-39](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/core/http/rate_limit.py#L30-L39) | 无条件信任 `X-Forwarded-For` 首段 | 绕过 nginx 直连端口时可伪造随机 IP 绕过限流，并灌 Redis 计数键 |
| 6 | [consumer.py:68-75](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/worker/consumer.py#L68-L75) | 常驻循环对 `_reap`/`_claim_one` 无异常隔离 | 队列表锁超时等瞬时错误直接终止消费循环，worker 进程退出 |
| 7 | [session.py:23-24](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/db/session.py#L23-L24) | 依赖收尾无条件 commit，不看状态码 | 先写库再 `return 4xx` 的 handler，改动仍被提交 |
| 8 | [config.py:48-56](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/core/config.py#L48-L56) | `jwt_secret` 有默认值、`session_cookie_secure` 默认 False，prod 不 fail fast | 漏配 `JWT_SECRET` 即可自签 access token 冒充超管；cookie 明文走 HTTP |

### 3.2 auth / masterdata / sales / system

| # | 定位 | 问题 | 影响 |
|---|---|---|---|
| 9 | [auth/service.py:91-93](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/auth/service.py#L91-L93) | 禁用账号走 refresh 只吊销会话，未失效 `user_cache`（对比 127-129 行） | 存量 access token 在 30 分钟缓存 TTL 内仍可通过鉴权，"全端下线"不成立 |
| 10 | [auth/stores.py:40-44](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/auth/stores.py#L40-L44) | 失败限流键只有 username、无 IP 维度；`INCR`+`EXPIRE` 非原子 | 定向打 5 次错密即可锁定 admin 15 分钟；进程中断会让计数键永不过期 → 永久锁定 |
| 11 | [auth/seed.py:36-41](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/auth/seed.py#L36-L41) | 超管/家人口令硬编码，无强制改密 | 部署后未改库即等同公开口令 |
| 12 | [masterdata/service/farm.py:65-71](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/masterdata/service/farm.py#L65-L71) | 更新接口把显式 `null` 直接 setattr 到 NOT NULL 列（`FarmUpdate.name` 可为 None） | `PUT {"name": null}` → 落库违反 NOT NULL → 500；plot/variety/customer 的 `name`、employee 的 `status` 同型 |
| 13 | [masterdata/service/plot.py:31-34](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/masterdata/service/plot.py#L31-L34) | 先判"果园是否存在"再判归属，错误码不同（1203 vs 1106） | 范围账号可枚举任意 `farm_id` 是否存在 |
| 14 | [system/queue.py:83-119](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/system/queue.py#L83-L119) + [reap:221-236](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/system/queue.py#L221-L236) | 重试上限只在 `fail()` 判断，`claim`/`reap` 不校验 `attempts` | 反复因租约过期被回收的毒任务会无限重领，永久占用并发槽 |
| 15 | [system/queue.py:95-101](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/system/queue.py#L95-L101) | 全局并发上限用同一快照内的标量子查询 | 多 worker 同时通过"running 数 < 上限"，实际并发超限 |
| 16 | [system/queue.py:249-262](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/system/queue.py#L249-L262) | 事件 `seq = max(seq)+1`，(run_id, seq) 只有普通索引 | 并发写事件产生重复 seq，时间线错乱 |

### 3.3 production / media / mobile

| # | 定位 | 问题 | 影响 |
|---|---|---|---|
| 17 | [production/service/plan.py:83-84](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/production/service/plan.py#L83-L84)（task/record/scouting 同型） | 更新接口显式 `null` 直写 NOT NULL 列；`_validate_range(data.get("start_at"))` 还会 TypeError | `PUT {"title": null}` → 500 而非 1001 |
| 18 | [production/service/report.py:53-55](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/production/service/report.py#L53-L55) | 进度读-改-写无行锁/乐观锁 | 并发上报（80、50）可让进度回退，或把 `done` 覆盖回 `doing` |
| 19 | [production/service/task.py:44-45](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/production/service/task.py#L44-L45) | `plan_id` 只校验存在，未校验与地块同果园 | 范围账号可用他园 plan 建/改任务，产生跨园脏引用 |
| 20 | [media/service/upload.py:79-80](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/media/service/upload.py#L79-L80) | 先 `await upload.read()` 全量读入，再校验大小 | 超大文件直接进内存，单请求即可打爆 worker（低成本 DoS） |
| 21 | [media/cleanup.py:21-52](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/media/cleanup.py#L21-L52) | 清理循环无轮次上限、同一事务；先删对象后删行；tick 无异常兜底 | 长事务持锁；对象已删但 commit 失败 → 行残留指向已删文件，`/raw` 500 |
| 22 | [mobile/repo.py:56-66](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/mobile/repo.py#L56-L66) | 今日页/待做只按 farm 过滤，"本人"仅参与排序 | `worker` 账号可读全园任务（与 seed 备注及 AGENTS 不符） |

### 3.4 decision（采集调度与数据）

| # | 定位 | 问题 | 影响 |
|---|---|---|---|
| 23 | [service/plans.py:130,148](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/service/plans.py#L130-L148) | 手动触发 `dedupe_key` 里放随机 batch | 永远不与历史 key 冲突 → 双击/前端重试会堆积多条 pending run，违反"采集触发必须幂等" |
| 24 | [ops/schedule.py:37-39](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/ops/schedule.py#L37-L39) + [schemas.py:79-80](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/schemas.py#L79-L80) | 时间窗只校验 `^\d{2}:\d{2}$`，`time(int(h),int(m))` 不校验范围 | 存 `25:00` 后每次 tick 抛 `ValueError`，`tick()` 无 try/except → **所有计划当天全部停止入队**，每 300s 复现 |
| 25 | [ops/schedule.py:83](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/ops/schedule.py#L83) | `skip_probability` 按"每日"设计，实现成"每 tick 摇一次" | 1h 窗口约 12 次机会，`50` 的实际跳过概率≈0.02%，配置近似失效 |
| 26 | [ops/schedule.py:87](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/ops/schedule.py#L87) + [jobs.py:33-34](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/jobs.py#L33-L34) | `interval_seconds`、`retry_cap`、`mode`、`watermark_*` 只存不用 | `interval_seconds=300` 实际一天只入队一次；计划级 `retry_cap` 写 10 也不生效 |
| 27 | [service/prices.py:67](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/service/prices.py#L67) | 日线按 UTC `.date()` 聚合，前端按东八区展示 | 北京时间 00:00–08:00 的采样归到前一日，日线整体错位一天 |
| 28 | [service/prices.py:45](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/service/prices.py#L45) + [repo/prices.py:76-81](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/repo/prices.py#L76-L81) | 硬编码 2000 条 + 时间升序截断 | `days=3650` 或多产区品种超 2000 点时，**保留最早**的 2000 点，最新行情从图上消失 |
| 29 | [execution/http_fetcher.py:116-117](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/execution/http_fetcher.py#L116-L117) | `max_bytes` 在整包读入后才校验 | 上游返回 GB 级响应时 worker 内存直接打满 |
| 30 | [execution/http_fetcher.py:95-97](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/execution/http_fetcher.py#L95-L97) | 每次 `fetch()` 新建 `AsyncClient` | 连接池/keep-alive 全废，翻页时每页一次 TLS 握手，加大目标站压力 |
| 31 | [filters.py:49](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/filters.py#L49) | `published_at`（naive）与 aware `now` 直接比较 | 政策页常见 `2026-12-10` 这类无偏移日期 → `TypeError` → 整轮 run 失败并退避重试 |
| 32 | [repo/plans.py:60-68](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/repo/plans.py#L60-L68) | 子任务计数未排除 `deleted_at` | 每编辑一次计划列表页 `subtask_count` 只增不减（4→8→12），与详情页不一致 |
| 33 | [collectors/base.py:209,234](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/collectors/base.py#L209-L234) | `risk_override` 只校验不应用 | 用户把节奏调保守（如 `key_pause_min_seconds=120`）实际无效，风控诉求落空且无告警 |
| 34 | [ops/maintenance.py:43-59](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/ops/maintenance.py#L43-L59) | 注释称"避免长事务"，实际所有批次共用同一事务到 tick 结束 | 首次清理 90 天数据时单事务持续数分钟，持大量行锁 |
| 35 | [repo/runs.py:24-30](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/repo/runs.py#L24-L30) | 按 `payload->'subtask_id'` 过滤并 `count(*)`，jsonb 表达式无索引 | 队列表增长后执行记录列表线性变慢 |

---

## 四、低危（值得顺手修）

| 定位 | 问题 |
|---|---|
| [snowflake.py:135-143](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/core/snowflake.py#L135-L143) | 时钟回拨落进 else 分支，直接下发新号段 → 可能重复生成历史 `(ms,seq)` |
| [logging.py:131-137](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/core/logging.py#L131-L137) | 归档 zip 已存在则跳过打包，但仍无条件删除批次源文件 → 半成品归档时永久丢日志 |
| [routers/health.py:62-69](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/routers/health.py#L62-L69) | 降级返回 503 时信封 `code` 仍为 0，按 `code!=0` 判失败的调用方会误判成功 |
| [db/probe.py:9-13](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/db/probe.py#L9-L13) | 吞 DB 异常未 rollback，会话进 aborted 态，响应发出后 commit 抛错 |
| [session_store.py:95-98](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/core/session_store.py#L95-L98) | `InMemorySessionStore._data` 从未使用，实际读模块级 `_SESSIONS`（测试间串味） |
| [worker/main.py:45](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/worker/main.py#L45) | 初始化日志未传 `log_dir`，worker 日志与 API 分家 |
| [consumer.py:69,151](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/worker/consumer.py#L69) | 每 2s 一次全表条件 UPDATE 的 `reap`，且 `+ timedelta(seconds=0)` 无意义 |
| [collectors/registry.py:46-62](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/collectors/registry.py#L46-L62) | `_LOADED = True` 在导入各采集器包**之前**置位，导入失败后注册表永久半成品 |
| [collectors/jd/spec.py:11,23](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/collectors/jd/spec.py#L11-L23) | `default_params.goods_ids` 为空数组，与自身 `min_length=1` 冲突（当前被 `enabled=False` 掩盖） |
| [execution/snapshots.py:21-22](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/execution/snapshots.py#L21-L22) | 封禁时把最多 200KB 拦截页原文落盘，且无保留期清理，与"不存原文"红线有张力 |
| [execution/http_fetcher.py:102](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/decision/execution/http_fetcher.py#L102) | 异常消息拼完整 URL，写入 `job_event.error` 与日志 → 带签名的 URL 可能泄露 |
| [media/policies.py:44,96-97](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/media/policies.py#L44) | xlsx 只校验 `PK\x03\x04` 魔数，任意 zip 改名即可通过 |
| [media/service/bind.py:49-52](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/media/service/bind.py#L49-L52) | 媒体绑定是 check-then-act，无唯一约束 → 并发重复绑定覆盖 `ref_id` |
| [masterdata/repo/customer.py:37-46](file:///Users/mac/Desktop/project/xm-pro/orchard/apps/api/app/modules/masterdata/repo/customer.py#L37-L46) | 客户/员工表无 `farm_id` 维度，检索不过滤果园（多果园启用后跨园回传手机号） |

---

## 五、覆盖情况

| 分组 | 覆盖文件 | 主要结论 |
|---|---|---|
| core + db + main/routers/scheduler/worker | 37 | 事务机制失效、中间件顺序与 Redis 降级、worker 续租异常 |
| auth / masterdata / sales / system | 42 | refresh 轮换与禁用缓存、限流键、显式 null、队列重试上限 |
| production / media / mobile | 37 | 删任务 FK、进度丢失更新、上传内存、mobile 越权面 |
| decision 业务层（pipeline/jobs/repo/router/service/ops） | 39 | 手动触发不幂等、时间窗未校验、配置项未生效、价格聚合 |
| decision 采集执行层（collectors/execution） | 37 | SSRF、max_bytes 后置、client 不复用、编码兜底、快照留存 |

- `ocr scan --preview` 命中 **198** 个文件 / 12874 行；上表按分组统计共 192 次读取（含少量跨模块依赖文件与空 `__init__.py`），未覆盖项为无内容的空包文件。
- 所有 Critical/High 结论均已回到源码逐行复核；中危以下问题来自分组审查，行号已核对文件，但未逐条复跑复现。
- 本报告只做审查，未修改 `xm-pro` 仓库任何文件。

## 六、可复现的验证命令

```bash
# 1) 预览范围（不调模型）
cd /Users/mac/Desktop/project/xm-pro
ocr scan --path orchard/apps/api/app --preview

# 2) 复核事务机制失效（只读）
cd orchard/apps/api && .venv/bin/python - <<'PY'
import collections
from app.main import app
from app.core.http.routing import CommitOnSuccessRoute
ctxs = []
for r in app.router.routes:
    if hasattr(r, "effective_route_contexts"):
        ctxs.extend(r.effective_route_contexts())
print(len(ctxs), collections.Counter(type(c.original_route).__name__ for c in ctxs))
print("CommitOnSuccess:", sum(isinstance(c.original_route, CommitOnSuccessRoute) for c in ctxs))
PY
# 实际输出：87 Counter({'APIRoute': 87}) / CommitOnSuccess: 0

# 3) 复核 SSRF 面
ocr scan --path orchard/apps/api/app/modules/decision/execution --preview
```
