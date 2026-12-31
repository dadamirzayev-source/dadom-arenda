from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from .config import config

engine = create_async_engine(config.database_url, pool_pre_ping=True)
Session = async_sessionmaker(engine, expire_on_commit=False)


async def get_session():
    """Одна транзакция на запрос: ошибка откатывает всё целиком."""
    async with Session() as s:
        yield s
