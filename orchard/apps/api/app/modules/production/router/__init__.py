"""production 路由聚合：plans / tasks / scouting-records / work-records。"""


from app.core.http.routing import make_router

from .plan import router as plan_router
from .record import router as record_router
from .scouting import router as scouting_router
from .task import router as task_router

router = make_router(prefix="/admin/production", tags=["production"])
router.include_router(plan_router)
router.include_router(task_router)
router.include_router(scouting_router)
router.include_router(record_router)

__all__ = ["router"]
