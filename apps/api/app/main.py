import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from starlette.middleware.sessions import SessionMiddleware

from app import models  # noqa: F401  — register models on Base.metadata
from app.api import api_router
from app.config import get_settings
from app.database.base import Base
from app.database.session import engine
from app.models._types import SCHEMAS
from app.services.events import hub
from app.services.runner import runner


def create_tables() -> None:
    # TODO(pranav): first Alembic migration after Pitch 3 (SDD §11.2). create_all is fine for the demo DB.
    with engine.begin() as conn:
        for schema in SCHEMAS:
            conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema}"'))
    Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_tables()
    hub.bind(asyncio.get_running_loop())
    await runner.open()
    yield
    await runner.close()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(SessionMiddleware, secret_key=settings.session_secret, session_cookie="dozly_session", same_site="lax")
    app.include_router(api_router)
    return app


app = create_app()
