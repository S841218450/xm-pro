from datetime import datetime

from sqlalchemy import DateTime, MetaData, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column

from app.core.snowflake import SnowflakeModule, snowflake_id
from app.core.utils import utc_now

# 命名约定：约束显式命名，保证 Alembic 后续迁移/autogenerate 稳定可比
NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """所有 ORM 模型的公共基类（约束按 NAMING_CONVENTION 显式命名）。"""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class SnowflakeIdMixin:
    """主键规范 mixin：id 用模块前缀雪花字符串（String(32)），不用自增/UUID。

    用法（业务模型声明模块即可）：
        class CropVariety(Base, IdTimestampMixin):
            __tablename__ = "crop_variety"
            __snowflake_module__ = SnowflakeModule.CROP_VARIETY
            name: Mapped[str] = mapped_column(String(64))

    未声明 `__snowflake_module__` 的模型没有主键默认值，插入时报 NOT NULL
    fail fast，避免静默生成无前缀 id。
    """

    __snowflake_module__: SnowflakeModule | None = None

    @declared_attr
    def id(cls) -> Mapped[str]:
        module = getattr(cls, "__snowflake_module__", None)
        default = (lambda: snowflake_id(module)) if module is not None else None
        return mapped_column(String(32), primary_key=True, default=default)

    # 时间戳：Python 侧默认值（UTC）保证 flush 后属性可用、不触发异步懒加载；
    # server_default 仅作 DDL 层兜底（裸 SQL 写入时由库补时间）。
    # created_at 建索引：列表默认按时间倒序（数据库规范 §5.1，DB-008 要求排序列有索引）。
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
        index=True,
        sort_order=999,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
        sort_order=999,
    )


# 兼容别名：时间戳与雪花主键同属该 mixin
IdTimestampMixin = SnowflakeIdMixin
