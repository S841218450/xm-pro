"""雪花 ID 生成器：4 位模块前缀 + 64 位雪花核心（自 orchard 域改版）。

id 布局：{module_code 4 位十进制}{core 约 18 位十进制}，共约 22 位字符串，
落 String(32) 主键列。module_code 前两位是业务大类（10 主数据/20 生产/
30 采收库存/40 销售/50 会员/60 认养预约/70 溯源内容/80 系统），后两位是
大类下的子业务号。core 结构 = 41 位毫秒时间戳（自定义纪元 2026-01-01）+
10 位机器位（pid 派生，API/worker 多进程共库不重号）+ 12 位同毫秒序列
（进程内加锁），数值域仍在有符号 int64 内。

同毫秒序列两种模式（ORCHARD_SNOWFLAKE_SEQ_MODE，默认 inc）：
- inc：自增。新毫秒从 0 起、同毫秒内 +1，时间严格有序，可按 id 粗略排序。
- rand：随机。新毫秒从随机值起、同毫秒内仍自增——整体按时间有序，但无法
  从 id 反推发号节奏或枚举遍历（会员/溯源码等防猜测场景）。

模块编码见 SnowflakeModule 枚举：所有新表主键、id 派生文件名、批次 id
一律以 snowflake_id(SnowflakeModule.MEMBER) 形式带模块调用；新实体先在
枚举里追加成员，未注册模块无法构造（fail fast，防止漏注册静默产生无前缀 id）。

id 规范（本项目约定）：
- 主键默认用雪花 id（字符串，String(32)），不用自增、不用 UUID；
- 仅外部令牌/溯源码/核销码等明确需要不可预测时，才另用随机码并配随机索引。
"""
from __future__ import annotations

import os
import random
import threading
import time
from enum import StrEnum

from app.core.config import settings

_EPOCH_MS = 1767225600000  # 2026-01-01T00:00:00Z
_MACHINE = os.getpid() % 1024


# 模块编码枚举：4 位前缀 = 前两位业务大类 + 后两位子业务。
# 大类编号按 10/20/30… 错开分配（不挨着排），每个大类预留 99 个子业务号；
# 同一新实体的子业务在大类内顺次追加，新大类取下一个空段（50、60…）。
class SnowflakeModule(StrEnum):
    # ---- 10xx 主数据模块 ----
    FARM = "1001"          # 果园/基地
    PLOT = "1002"          # 地块
    CROP_VARIETY = "1003"  # 品种
    PLANTING_BATCH = "1004"  # 种植批次
    TREE = "1005"          # 果树
    EMPLOYEE = "1006"      # 员工
    SUPPLIER = "1007"      # 供应商
    CUSTOMER = "1008"      # 客户
    WAREHOUSE = "1009"     # 仓库/库位

    # ---- 20xx 生产模块 ----
    WORK_PLAN = "2001"     # 生产计划
    WORK_TASK = "2002"     # 农事任务
    WORK_RECORD = "2003"   # 执行记录
    SCOUTING_RECORD = "2004"  # 巡园/病虫害
    MATERIAL = "2005"      # 农资档案
    MATERIAL_TXN = "2006"  # 农资流水
    TASK_REPORT = "2007"   # 任务上报事件

    # ---- 30xx 采收与库存模块 ----
    HARVEST_BATCH = "3001"  # 采收批次
    HARVEST_GRADE = "3002"  # 分级
    QUALITY_CHECK = "3003"  # 质检
    PRODUCT = "3004"        # 商品
    SKU = "3005"            # SKU
    STOCK_LOT = "3006"      # 库存批次
    STOCK_TXN = "3007"      # 鲜果库存流水

    # ---- 40xx 销售模块 ----
    SALES_ORDER = "4001"   # 订单
    ORDER_ITEM = "4002"    # 订单明细
    PAYMENT = "4003"       # 支付记录
    SHIPMENT = "4004"      # 发货/物流
    REFUND = "4005"        # 退款

    # ---- 50xx 会员模块 ----
    MEMBER = "5001"        # H5 会员
    ADDRESS = "5002"       # 收货地址
    COUPON = "5003"        # 优惠券

    # ---- 60xx 认养与预约模块 ----
    ADOPTION_PLAN = "6001"  # 认养套餐
    ADOPTION = "6002"       # 认养记录
    ADOPTION_UPDATE = "6003"  # 生长更新
    PICKUP_SLOT = "6004"   # 采摘时段
    PICKUP_BOOKING = "6005"  # 采摘预约

    # ---- 70xx 溯源与内容模块 ----
    TRACE_BATCH = "7001"   # 溯源批次
    TRACE_EVENT = "7002"    # 溯源事件
    CONTENT = "7003"       # 内容（banner/文章）

    # ---- 80xx 系统模块 ----
    SYS_USER = "8001"      # 员工账号
    ROLE = "8002"          # 角色
    AUDIT_LOG = "8003"     # 审计日志
    FILE_ASSET = "8004"    # 文件资产
    NOTIFICATION = "8005"  # 通知
    JOB_RUN = "8008"       # 队列执行（通用任务事实）
    JOB_EVENT = "8009"     # 执行事件（链路追踪）
    MEDIA_ASSET = "8010"   # 公共媒体资产（用户上传）

    # ---- 90xx 决策辅助模块（采集） ----
    GOODS_PRICE_SNAPSHOT = "9001"  # 产地行情价格快照（时序）
    COLLECT_PLAN = "9006"         # 采集计划
    COLLECT_SUBTASK = "9007"      # 计划 × 采集器（平台）
    COLLECT_KEYWORD = "9008"      # run 内关键词步骤
    COLLECT_RAW_ITEM = "9009"     # 原始抽取行
    COLLECT_BASE_ITEM = "9010"    # 指纹去重后基底
    COLLECT_FILTER_RULE = "9011"  # 过滤规则
    COLLECT_SETTING = "9012"      # 采集开关（单行配置）
    COLLECT_TRANSCRIPT_CHUNK = "9013"  # 转写片级缓存（audio sha256 + engine）
    COLLECT_TRANSCRIPT_USAGE = "9014"  # 转写用量记录（按次）


_lock = threading.Lock()
_last_ms = 0
_seq = 0


def _new_ms_start_seq() -> int:
    """新毫秒的序列起点：inc 从 0 起自增；rand 随机起点（同毫秒内仍自增）。"""
    if settings.snowflake_seq_mode == "rand":
        return random.getrandbits(12)
    return 0


def snowflake_id(module: SnowflakeModule) -> str:
    """生成带模块前缀的雪花 id（十进制字符串，时间有序、全局唯一）。

    例：snowflake_id(SnowflakeModule.MEMBER) -> "5001" + 18 位核心。
    """
    global _last_ms, _seq
    with _lock:
        now = time.time_ns() // 1_000_000
        if now == _last_ms:
            _seq = (_seq + 1) & 0xFFF
            if _seq == 0:  # 同毫秒序列耗尽：自旋到下一毫秒
                while now <= _last_ms:
                    now = time.time_ns() // 1_000_000
                _seq = _new_ms_start_seq()
        else:
            _seq = _new_ms_start_seq()
        _last_ms = now
        raw = ((now - _EPOCH_MS) << 22) | (_MACHINE << 12) | _seq
    return f"{module.value}{raw}"
