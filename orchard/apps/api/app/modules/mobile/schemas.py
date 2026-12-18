"""mobile 出入参模型：今日页聚合只回摘要，不内嵌明细（02 契约约束 1）。

任务卡片只带卡片列（类型/地块/负责人/状态/计划时间），详情字段
（remark/farm_id/审计时间）一律走 /mobile/tasks/{id} 详情接口；
价格卡带产地与采样时间，「来源」即产地 region。
"""

from datetime import datetime

from pydantic import BaseModel


class HomeTaskItem(BaseModel):
    """今日任务卡片（本人任务在前由 items 顺序保证）。"""

    id: str
    type: str
    title: str
    plot_name: str
    assignee_name: str | None
    status: str
    planned_at: datetime
    is_mine: bool


class HomeTasksBlock(BaseModel):
    """今日任务进度口径：total/done 为今日计划任务，overdue 为已过计划时间的
    未完成任务（含往日顺延，顺延不考核但提醒）；items 为待做任务（open 且不晚于
    今日末，顺延与本人优先，截断 20 条）。"""

    total: int
    done: int
    overdue: int
    items: list[HomeTaskItem]


class HomeAlertsBlock(BaseModel):
    """预警条：weather 为一句话预警（橙/红置顶），随「间隔期配置 + 天气
    提醒」批次接入，当前恒为 None；scouting_attention = 本果园近 7 日
    severity 非 low 的巡园记录数。"""

    weather: str | None = None
    scouting_attention: int


class HomePriceItem(BaseModel):
    """价格卡条目：最新采样价 + 产地列表（来源）+ 采样时间。"""

    variety: str
    latest_price: str
    latest_at: datetime
    unit: str
    samples: int
    regions: list[str]


class HomePricesBlock(BaseModel):
    items: list[HomePriceItem]


class MobileHomeOut(BaseModel):
    """今日页四块摘要：任务/进度、预警、价格卡；date 为东八区今日日期。"""

    date: str
    tasks: HomeTasksBlock
    alerts: HomeAlertsBlock
    prices: HomePricesBlock
