import alembic.command
import alembic.config
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession

from ..settings import Settings

# Remember to import your models here for alembic to discover them
from .models import Ingredient, MenuItem, Order, CookingTask


async def run_migrations(engine):
    alembic_cfg = alembic.config.Config("alembic.ini")
    alembic_cfg.set_main_option("sqlalchemy.url", str(engine.url))
    async with AsyncSession(engine) as conn:
        alembic_cfg.attributes['connection'] = conn
        await conn.run_sync(run_migration_sync, alembic_cfg)

def run_migration_sync(conn, alembic_cfg):
    # alembic.command.upgrade(alembic_cfg, "head")
    pass

def create_db_engine(settings: Settings):
    return create_async_engine(
        settings.db_url,
        echo=True,
        pool_pre_ping=True,
        pool_size=20
    )

