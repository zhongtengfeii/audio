from alembic import context
from atguigu.app.models.models import Base
from atguigu.common.event_loop import run_async
from atguigu.infrastructure.db import engine


def migrate(connection):
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run():
    async with engine.connect() as conn:
        await conn.run_sync(migrate)
    await engine.dispose()


run_async(run())
