"""production 模块共享的业务校验（引用数据只读检查 + 范围判定）。"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http.error_codes import PROD_REF_NOT_FOUND
from app.core.http.exceptions import BizError
from app.modules.masterdata import repo as masterdata_repo
from app.modules.masterdata import service as masterdata_service
from app.modules.masterdata.models import Employee, Plot

from .. import repo
from ..models import WorkPlan


async def require_plot(session: AsyncSession, plot_id: str) -> Plot:
    plot = await masterdata_repo.get_plot(session, plot_id)
    if plot is None:
        raise BizError(PROD_REF_NOT_FOUND, f"地块不存在或已删除：{plot_id}")
    return plot


async def require_employee(session: AsyncSession, employee_id: str) -> Employee:
    employee = await masterdata_repo.get_employee(session, employee_id)
    if employee is None:
        raise BizError(PROD_REF_NOT_FOUND, f"员工不存在或已删除：{employee_id}")
    return employee


async def require_operator(session: AsyncSession, employee_id: str) -> Employee:
    """操作人须在本果园家人名单（H5-0 §1）：未删且在职，复用 masterdata 公开校验。"""
    return await masterdata_service.ensure_active_employee(
        session, employee_id, error_code=PROD_REF_NOT_FOUND
    )


async def require_plan(session: AsyncSession, plan_id: str) -> WorkPlan:
    plan = await repo.get_plan(session, plan_id)
    if plan is None:
        raise BizError(PROD_REF_NOT_FOUND, f"生产计划不存在：{plan_id}")
    return plan
