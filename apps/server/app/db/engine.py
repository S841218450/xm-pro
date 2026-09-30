from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings


def create_engine_and_session(database_url: str):
    engine = create_async_engine(database_url, echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    return engine, session_factory


def get_engine_and_session():
    settings = get_settings()
    return create_engine_and_session(settings.database_url)


engine, async_session_factory = get_engine_and_session()


async def get_db():
    async with async_session_factory() as session:
        yield session
