import logging
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, Depends, Request
from sqlalchemy.engine.base import Engine
from sqlmodel import Session

from vsm_restaurant.db import run_migrations, create_db_engine
from vsm_restaurant.settings import Settings
from vsm_restaurant.web.payment import preload_data

logger = logging.getLogger(__name__)

settings = Settings()


def get_settings(request: Request):
    return request.app.state.settings


def get_engine(request: Request):
    return request.app.state.engine


def get_session(engine: Engine = Depends(get_engine)):
    with Session(engine) as session:
        yield session



SessionDep = Annotated[Session, Depends(get_session)]


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.settings = settings
    
    print("Creating DB engine")
    engine = create_db_engine(settings)
    print("Run migrations")
    await run_migrations(engine)

    app.state.engine = engine
    await preload_data(app)

    yield # Wait until the app shuts down

    await app.state.engine.dispose()
    print("Context manager: Application was stoped")

