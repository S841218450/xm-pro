"""雪花 ID 生成器与 ORM 主键 mixin 的行为测试（内存 SQLite）。"""

import pytest
from sqlalchemy import String, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Mapped, mapped_column

from app.core.snowflake import SnowflakeModule, snowflake_id
from app.db.base import Base, IdTimestampMixin


def test_id_format_and_prefix() -> None:
    member_id = snowflake_id(SnowflakeModule.MEMBER)
    order_id = snowflake_id(SnowflakeModule.SALES_ORDER)

    assert member_id[:4] == "5001"
    assert order_id[:4] == "4001"
    assert len(member_id) == 22
    assert member_id.isdigit()
    assert order_id.isdigit()


def test_id_monotonic_increasing() -> None:
    ids = [snowflake_id(SnowflakeModule.PLOT) for _ in range(100)]

    assert len(set(ids)) == 100
    assert ids == sorted(ids)


def test_module_enum_covers_arch_modules() -> None:
    values = [m.value for m in SnowflakeModule]

    assert len(values) == len(set(values)), "模块编码不得重复"


class CropVariety(Base, IdTimestampMixin):
    """测试用模型：声明品种模块。"""

    __tablename__ = "test_crop_variety"
    __snowflake_module__ = SnowflakeModule.CROP_VARIETY

    name: Mapped[str] = mapped_column(String(64))


@pytest.mark.asyncio
async def test_orm_default_id_on_flush() -> None:
    engine = create_async_engine("sqlite+aiosqlite://")
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as session:
            row = CropVariety(name="苹果")
            session.add(row)
            await session.flush()

            assert row.id is not None
            assert row.id[:4] == "1003"
            assert len(row.id) == 22

            row2 = CropVariety(name="梨")
            session.add(row2)
            await session.flush()
            assert row2.id != row.id

            found = (await session.execute(select(CropVariety))).scalars().all()
            assert len(found) == 2
    finally:
        await engine.dispose()
