from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from cpnh_assistant.config import settings


class Base(DeclarativeBase):
    pass


def make_session_factory() -> async_sessionmaker[AsyncSession]:
    """Create a new engine + session factory.

    Each event loop (FastAPI, Slack bot) should call this once to get
    its own engine, avoiding cross-loop connection sharing.
    """
    engine = create_async_engine(settings.database_url, echo=False)
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


# Default session factory — used by FastAPI (the main event loop).
async_session = make_session_factory()


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with async_session() as session:
        yield session
