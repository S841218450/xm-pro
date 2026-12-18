"""H5-0 数据范围：sys_user 补员工/果园外键，work_record 补操作人列

- sys_user.employee_id 由裸列升级为 employee.id 外键；新增 farm_id 外键，
  登录态携带果园归属（家人账号按果园切范围，全局账号两列为空 = 不限）；
- work_record.operator_employee_id 记录操作人（家人名单选择器，不硬绑账号）。

前提：存量 sys_user.employee_id 无指向不存在员工的脏数据，否则外键创建失败。

Revision ID: f6a9b4c2d8e1
Revises: e3b7a5c9d412
Create Date: 2026-12-18

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f6a9b4c2d8e1"
down_revision: str | Sequence[str] | None = "e3b7a5c9d412"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("sys_user", sa.Column("farm_id", sa.String(32), nullable=True))
    op.create_foreign_key("fk_sys_user_farm_id_farm", "sys_user", "farm", ["farm_id"], ["id"])
    op.create_index("ix_sys_user_farm_id", "sys_user", ["farm_id"])
    op.create_foreign_key(
        "fk_sys_user_employee_id_employee", "sys_user", "employee", ["employee_id"], ["id"]
    )
    op.create_index("ix_sys_user_employee_id", "sys_user", ["employee_id"])

    op.add_column(
        "work_record", sa.Column("operator_employee_id", sa.String(32), nullable=True)
    )
    op.create_foreign_key(
        "fk_work_record_operator_employee_id_employee",
        "work_record",
        "employee",
        ["operator_employee_id"],
        ["id"],
    )
    op.create_index(
        "ix_work_record_operator_employee_id", "work_record", ["operator_employee_id"]
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_work_record_operator_employee_id", table_name="work_record")
    op.drop_constraint(
        "fk_work_record_operator_employee_id_employee", "work_record", type_="foreignkey"
    )
    op.drop_column("work_record", "operator_employee_id")

    op.drop_index("ix_sys_user_employee_id", table_name="sys_user")
    op.drop_constraint(
        "fk_sys_user_employee_id_employee", "sys_user", type_="foreignkey"
    )
    op.drop_index("ix_sys_user_farm_id", table_name="sys_user")
    op.drop_constraint("fk_sys_user_farm_id_farm", "sys_user", type_="foreignkey")
    op.drop_column("sys_user", "farm_id")
