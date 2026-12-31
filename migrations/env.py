import asyncio

from alembic import context

from app.db import engine
from app.models import Base


def run(connection):
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def main():
    async with engine.connect() as c:
        await c.run_sync(run)
        await c.commit()
    await engine.dispose()


asyncio.run(main())
