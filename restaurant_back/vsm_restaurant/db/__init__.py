import asyncio

import alembic.command
import alembic.config
from sqlalchemy import create_engine

from ..settings import Settings

# Remember to import your models here for alembic to discover them
from .models import Ingredient, MenuItem, Order, CookingTask  # noqa: F401


def _apply_migrations(engine) -> None:
    alembic_cfg = alembic.config.Config("alembic.ini")
    alembic_cfg.set_main_option("sqlalchemy.url", str(engine.url))

    with engine.connect() as connection:
        alembic_cfg.attributes["connection"] = connection
        alembic.command.upgrade(alembic_cfg, "head")


async def run_migrations(engine) -> None:
    await asyncio.to_thread(_apply_migrations, engine)


def create_db_engine(settings: Settings):
    return create_engine(
        settings.db_url,
        echo=True,
        pool_pre_ping=True,
        pool_size=20,
    )
