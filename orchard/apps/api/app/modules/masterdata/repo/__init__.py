"""masterdata 数据访问：按资源拆分子模块，此处统一 re-export（调用点不感知拆分）。"""

from .farm import count_active_plots, farm_name_exists, get_farm, list_farms
from .plot import get_plot, list_plots, plot_name_exists
from .variety import get_variety, list_varieties, variety_name_exists

__all__ = [
    "count_active_plots",
    "farm_name_exists",
    "get_farm",
    "get_plot",
    "get_variety",
    "list_farms",
    "list_plots",
    "list_varieties",
    "plot_name_exists",
    "variety_name_exists",
]
