"""采集模块路由聚合：plans / collectors / runs / prices / infos / monitor / rules / workbench。"""


from app.core.http.routing import make_router

from .collectors import router as collectors_router
from .infos import router as infos_router
from .monitor import router as monitor_router
from .plans import router as plans_router
from .prices import router as prices_router
from .rules import router as rules_router
from .runs import router as runs_router
from .workbench import router as workbench_router

router = make_router(prefix="/admin/decision", tags=["decision"])
router.include_router(plans_router)
router.include_router(collectors_router)
router.include_router(runs_router)
router.include_router(prices_router)
router.include_router(infos_router)
router.include_router(monitor_router)
router.include_router(rules_router)
router.include_router(workbench_router)

__all__ = ["router"]
