"""权限码注册表：`module:action` 两段式（见架构 §2/§9）。

- 角色的 role.permissions 存权限码列表，`"*"` 为超管通配；
- 菜单/按钮/接口三处使用同一码，接口侧经 auth.deps.require_permission 校验；
- 新模块的权限码先在这里登记，再挂到角色上。
"""

# masterdata：果园/地块/品种等主数据维护
MASTERDATA_READ = "masterdata:read"
MASTERDATA_WRITE = "masterdata:write"

# production：生产计划 / 农事排产 / 巡园 / 用药与施肥记录
PRODUCTION_READ = "production:read"
PRODUCTION_WRITE = "production:write"

# sales：销售台账（V1 最小：记一笔 + 列表 + 已收/未收）
SALES_READ = "sales:read"
SALES_WRITE = "sales:write"

# decision：采集计划 / 执行记录 / 采集器能力
DECISION_READ = "decision:read"
DECISION_WRITE = "decision:write"

# media：公共媒体上传（照片/导入文件）
MEDIA_UPLOAD = "media:upload"

# 通配权限（仅 super_admin 角色持有）
ALL_PERMISSIONS = "*"
