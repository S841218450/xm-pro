"""统一错误码注册表：BizError 的 code 一律取这里的常量，禁止散落魔法数字。

段位规划（docs/架构/系统架构.md §4）：
1000 通用 / 1100 认证 / 1200 主数据 / 1300 生产 / 1400 农资 / 1500 采收库存 /
1600 销售支付 / 1700 会员认养预约 / 1800 溯源内容 / 1900 系统。
新模块按段位追加，同段内顺次编号；code 与 msg 语义一一对应，前端按 code 分支处理。
"""

# ---- 10xx 通用 ----
GENERIC_ERROR = 1000  # 未处理异常（全局 handler 兜底，HTTP 500）
VALIDATION_ERROR = 1001  # 参数校验失败（RequestValidationError handler）
NOT_FOUND = 1004  # 路由不存在（StarletteHTTPException 404 映射，禁止直接用 HTTP 状态码当 code）
HTTP_ERROR = 1005  # 其他 HTTP 层错误（405/415 等，StarletteHTTPException 兜底映射）
IDEMPOTENCY_KEY_CONFLICT = 1007  # 幂等键重复用于不同请求体（接口规范 §6）
RATE_LIMITED = 1008  # 触发接口限流（HTTP 429，决策 2026-12-14 §2.3）

# ---- 11xx 认证 ----
AUTH_INVALID_CREDENTIALS = 1101  # 用户名或密码错误
AUTH_TOKEN_INVALID = 1102  # 令牌缺失/无效/已过期（HTTP 401）
AUTH_FORBIDDEN = 1103  # 权限不足（HTTP 403）
AUTH_USER_DISABLED = 1104  # 账号已禁用
AUTH_TOO_MANY_ATTEMPTS = 1105  # 登录失败次数过多被锁定（HTTP 429，决策 2026-12-14 §2.2）
SCOPE_NOT_FOUND = 1106  # 资源不存在或不属于当前用户/果园（数据范围越权，不泄露存在性，H5-0）

# ---- 20xx 决策辅助 / 采集 ----
COLLECT_COLLECTOR_NOT_FOUND = 2001  # 采集器不存在或已停用
COLLECT_PARAM_INVALID = 2002  # 采集参数不合法（含关键词数量超限）
COLLECT_FIELD_INVALID = 2003  # 采集字段不合法或缺少必需字段
COLLECT_RISK_TOO_AGGRESSIVE = 2004  # 风险档只允许比默认更保守
DECISION_PLAN_NOT_FOUND = 2005  # 采集计划不存在
DECISION_RUN_NOT_FOUND = 2006  # 执行记录不存在
DECISION_COOLDOWN_ACTIVE = 2007  # 平台冷却中，本轮不入队
DECISION_INFO_NOT_FOUND = 2008  # 政策/资讯不存在
DECISION_COLLECT_DISABLED = 2009  # 采集已关闭（总开关或该采集器被停用）
DECISION_DUPLICATE = 2010  # 同一业务键已存在（价格同采样时刻/资讯指纹重复）
DECISION_ASSET_NOT_FOUND = 2011  # 文件资产（失败快照）不存在
DECISION_RAW_NOT_FOUND = 2012  # 采集原始行不存在
DECISION_RULE_NOT_FOUND = 2013  # 过滤规则不存在
DECISION_PROBE_BLOCKED = 2014  # 试采被目标站拒绝（403/429/503）
DECISION_PROBE_FAILED = 2015  # 试采抓取或解析失败

# ---- 12xx 主数据 ----
MD_NOT_FOUND = 1201  # 目标不存在（含软删后）
MD_NAME_EXISTS = 1202  # 同类目下名称重复
MD_REF_NOT_FOUND = 1203  # 引用的关联数据不存在（如地块所属果园）
MD_FARM_HAS_PLOTS = 1204  # 果园下仍有未删除地块

# ---- 13xx 生产 ----
PROD_PLAN_NOT_FOUND = 1301  # 生产计划不存在
PROD_TASK_NOT_FOUND = 1302  # 农事排产任务不存在
PROD_RECORD_NOT_FOUND = 1303  # 用药/施肥记录不存在
PROD_SCOUTING_NOT_FOUND = 1304  # 巡园记录不存在
PROD_REF_NOT_FOUND = 1305  # 引用的地块/计划/员工不存在或不可用
PROD_PLAN_HAS_TASKS = 1306  # 生产计划下仍有任务，禁止删除
PROD_TIME_RANGE_INVALID = 1307  # 计划结束时间早于开始时间
PROD_TASK_ALREADY_DONE = 1308  # 任务已完成，不可重复上报（先登记，随移动端上报接口启用）
PROD_REPORT_CONFLICT = 1309  # 离线补传与线上数据冲突，需人工确认（先登记，随移动端上报接口启用）
PROD_TASK_HAS_RECORDS = 1310  # 任务已有上报/关联作业记录，禁止删除或更换地块
PROD_STATUS_TRANSITION_INVALID = 1311  # 农事任务状态不允许该流转
PROD_RECORD_FROM_TASK_REPORT = 1312  # 任务上报产生的作业记录不可改删

# ---- 16xx 销售台账（V1 最小：记一笔 + 列表 + 已收/未收） ----
SALE_ORDER_NOT_FOUND = 1601  # 台账记录不存在
SALE_REF_NOT_FOUND = 1602  # 引用的果园/客户不存在或已删除

# ---- 19xx 系统（Agent 草稿/降级，随移动端 Agent 接口启用） ----
MOBILE_ACTION_EXPIRED = 1901  # 草稿卡片已过期或已处理（先登记）
MOBILE_AGENT_UNAVAILABLE = 1902  # Agent 不可用，已降级为列表/表单（先登记）
