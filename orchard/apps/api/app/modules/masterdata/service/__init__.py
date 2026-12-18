"""masterdata 业务：按资源拆分子模块，此处统一 re-export（调用点不感知拆分）。

约定：service 只组装与校验，flush 落库不 commit（由 get_session 统一提交）。
"""

from .customer import (
    create_customer,
    delete_customer,
    get_customer,
    list_customers,
    update_customer,
)
from .employee import (
    create_employee,
    delete_employee,
    ensure_active_employee,
    get_employee,
    list_employees,
    update_employee,
)
from .farm import create_farm, delete_farm, get_farm, list_farms, update_farm
from .plot import create_plot, delete_plot, get_plot, list_plots, update_plot
from .variety import (
    create_variety,
    delete_variety,
    get_variety,
    list_varieties,
    update_variety,
)

__all__ = [
    "create_customer",
    "create_employee",
    "create_farm",
    "create_plot",
    "create_variety",
    "delete_customer",
    "delete_employee",
    "delete_farm",
    "delete_plot",
    "delete_variety",
    "ensure_active_employee",
    "get_customer",
    "get_employee",
    "get_farm",
    "get_plot",
    "get_variety",
    "list_customers",
    "list_employees",
    "list_farms",
    "list_plots",
    "list_varieties",
    "update_customer",
    "update_employee",
    "update_farm",
    "update_plot",
    "update_variety",
]
