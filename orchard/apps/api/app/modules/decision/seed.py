"""初始采集计划 seed（幂等，可重复执行）。

用法：
    cd orchard/apps/api && uv run python -m app.modules.decision.seed

口径：
- 8 个计划覆盖当前 12 个启用采集器；`gx_gov` 因自治区与青秀区的列表文件名不同
  （index.shtml / index.html + 是否可翻页）拆在两个计划里，共 13 个子任务；
- 幂等键是计划名：同名计划已存在就跳过，不覆盖用户在页面里做的参数调整；
- 子任务统一走 `validate_subtask`，参数/字段不合法会在 seed 阶段直接报错；
- 调度当前按「子任务每日一次」入队（`dedupe_key=collect:{subtask_id}:{date}`），
  `window_from/window_to` 只决定当天的入队时段，`skip_probability` 保持 0（自用单次跑满）。
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import session_factory

from .collectors import get_collector
from .models import CollectPlan
from .schemas import PlanIn, SubTaskIn
from .service import create_plan


@dataclass(frozen=True)
class SeedSubtask:
    collector_code: str
    keywords: tuple[str, ...] = ()
    # 覆盖采集器默认参数（不传则用 spec.default_params）
    params: dict[str, object] = field(default_factory=dict)
    max_pages_per_keyword: int = 1


@dataclass(frozen=True)
class SeedPlan:
    name: str
    window_from: str
    window_to: str
    remark: str
    subtasks: tuple[SeedSubtask, ...]


# 南宁区县白名单：LOW 风险档关键词上限 10 个，马山县/隆安县未列入，
# 需要时在页面里拆第二个气象计划即可（同计划内采集器不能重复）。
_NANNING_DISTRICTS = (
    "青秀区",
    "兴宁区",
    "江南区",
    "西乡塘区",
    "良庆区",
    "邕宁区",
    "武鸣区",
    "宾阳县",
    "横州市",
    "上林县",
)

SEED_PLANS: tuple[SeedPlan, ...] = (
    SeedPlan(
        name="价格·农资日更",
        window_from="04:00",
        window_to="06:00",
        remark="惠农网广西产地价 + 统计局农资旬报 + 200 指数 + 商务部地方监测",
        subtasks=(
            # 广西（省级）行情列表：list_urls 用站点筛选后的第 1 页 URL，翻页由采集器推导
            SeedSubtask(
                collector_code="hui_nong",
                params={
                    "list_urls": [
                        "https://www.cnhnb.com/hangqing/cdlist-0-0-20-0-0-1/",
                    ]
                },
                max_pages_per_keyword=2,
            ),
            SeedSubtask(collector_code="stats_agri_input"),
            SeedSubtask(collector_code="moa_index"),
            # 列表层已按 [生产资料] 过滤，关键词只用于保留广西/南宁两条序列
            SeedSubtask(collector_code="mofcom_local", keywords=("广西", "南宁")),
        ),
    ),
    SeedPlan(
        name="政策·部委与自治区",
        window_from="07:00",
        window_to="08:00",
        remark="农业农村部政策法规 + 广西农业农村厅通知公告",
        subtasks=(
            SeedSubtask(collector_code="moa_gov"),
            SeedSubtask(
                collector_code="gx_gov",
                params={
                    "sites": ["http://nynct.gxzf.gov.cn/zwgk/tzgg/"],
                    "page_size": 20,
                    "index_name": "index.shtml",
                },
                max_pages_per_keyword=2,
            ),
        ),
    ),
    SeedPlan(
        name="政策·青秀区动态",
        window_from="08:00",
        window_to="09:00",
        remark="青秀区政务动态：该站无翻页，max_pages=1；长塘镇稿件靠最新 10 条覆盖",
        subtasks=(
            SeedSubtask(
                collector_code="gx_gov",
                params={
                    "sites": ["http://www.qingxiu.gov.cn/yaowen/qxdt/"],
                    "page_size": 20,
                    "index_name": "index.html",
                },
                max_pages_per_keyword=1,
            ),
        ),
    ),
    SeedPlan(
        name="资讯·前沿",
        window_from="09:00",
        window_to="10:00",
        remark="中国农科院要闻 + 中国农业农村信息网（标题/摘要，不存原文）",
        subtasks=(
            SeedSubtask(collector_code="caas_news"),
            SeedSubtask(collector_code="agri_info", max_pages_per_keyword=2),
        ),
    ),
    SeedPlan(
        name="农资资讯·行情",
        window_from="10:00",
        window_to="11:00",
        remark="中肥网化肥行情标题（正文需 VIP，不抓正文）",
        subtasks=(SeedSubtask(collector_code="fert_news"),),
    ),
    SeedPlan(
        name="知识·B站农技",
        window_from="11:00",
        window_to="12:00",
        remark="B站视频搜索（WBI 签名）：柑橘种植/病虫害关键词，只收标题摘要与互动字段",
        subtasks=(
            SeedSubtask(
                collector_code="bilibili_search",
                keywords=("柑橘种植", "柑橘病虫害", "沃柑种植", "砂糖橘种植"),
                max_pages_per_keyword=2,
            ),
        ),
    ),
    SeedPlan(
        name="知识·B站评论（示例）",
        window_from="12:00",
        window_to="13:00",
        remark="按 BV 号采评论（主楼+子楼）；游标用 pagination_str，页数预算含子楼请求",
        subtasks=(
            SeedSubtask(
                collector_code="bilibili_reply",
                keywords=("BV1AYC3zaEBt",),
                max_pages_per_keyword=10,
            ),
        ),
    ),
    SeedPlan(
        name="气象预警·南宁",
        window_from="06:00",
        window_to="07:00",
        remark="全国预警全量接口 + 区县白名单关键词过滤，未命中记 keyword_miss",
        subtasks=(
            SeedSubtask(collector_code="weather_alarm", keywords=_NANNING_DISTRICTS),
        ),
    ),
)


def _subtask_payload(seed: SeedSubtask) -> SubTaskIn:
    """把 seed 声明收敛成子任务入参：字段全选、参数用默认值兜底。"""
    spec = get_collector(seed.collector_code)
    if spec is None or not spec.enabled:
        raise RuntimeError(f"采集器不存在或已停用：{seed.collector_code}")
    return SubTaskIn(
        collector_code=seed.collector_code,
        keywords=list(seed.keywords),
        params={**spec.default_params, **seed.params},
        fields=list(spec.available_fields),
        max_pages_per_keyword=seed.max_pages_per_keyword,
    )


async def seed_plans(session: AsyncSession) -> list[str]:
    """按计划名幂等创建初始计划；返回本次新建的计划名（已存在的不动）。"""
    names = [item.name for item in SEED_PLANS]
    existing = set(
        (await session.scalars(select(CollectPlan.name).where(CollectPlan.name.in_(names)))).all()
    )
    created: list[str] = []
    for item in SEED_PLANS:
        if item.name in existing:
            continue
        await create_plan(
            session,
            PlanIn(
                name=item.name,
                window_from=item.window_from,
                window_to=item.window_to,
                remark=item.remark,
                subtasks=[_subtask_payload(sub) for sub in item.subtasks],
            ),
        )
        created.append(item.name)
    return created


async def seed() -> None:
    """幂等 seed 入口。"""
    async with session_factory() as session:
        created = await seed_plans(session)
        await session.commit()
    if created:
        print(f"初始采集计划：新建 {len(created)} 个（{'、'.join(created)}）")
    else:
        print("初始采集计划已存在，跳过（seed 幂等）")


if __name__ == "__main__":
    asyncio.run(seed())
