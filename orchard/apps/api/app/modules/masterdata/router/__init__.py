"""masterdata 路由聚合：按资源拆分后在此合并为一个 router。

外部只需 `from app.modules.masterdata.router import router`，与单文件形态无差异。
"""

from fastapi import APIRouter

from .farm import router as farm_router
from .plot import router as plot_router
from .variety import router as variety_router

router = APIRouter(prefix="/admin/masterdata", tags=["masterdata"])
router.include_router(farm_router)
router.include_router(plot_router)
router.include_router(variety_router)

__all__ = ["router"]
