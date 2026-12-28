"""masterdata 路由聚合：按资源拆分后在此合并为一个 router。

外部只需 `from app.modules.masterdata.router import router`，与单文件形态无差异。
"""


from app.core.http.routing import make_router

from .customer import router as customer_router
from .employee import router as employee_router
from .farm import router as farm_router
from .plot import router as plot_router
from .variety import router as variety_router

router = make_router(prefix="/admin/masterdata", tags=["masterdata"])
router.include_router(farm_router)
router.include_router(plot_router)
router.include_router(variety_router)
router.include_router(employee_router)
router.include_router(customer_router)

__all__ = ["router"]
