
from contextlib import asynccontextmanager
import os

from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect

from app.api.routers import api_router
from app.api.routes import router as legacy_router
from app.core.config import BACKEND_ROOT, settings
from app.core.logging import logger
from app.db.postgres import engine


def _ensure_database_schema() -> None:
    """Ensure PostgreSQL tables exist on startup (e.g. after a fresh DB container)."""
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return
    try:
        existing = set(inspect(engine).get_table_names())
        required = {"documents", "document_chunks", "conversations", "messages", "feedback"}
        if not required.issubset(existing):
            alembic_cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
            command.upgrade(alembic_cfg, "head")
            logger.info("Applied database schema migrations on startup")
    except Exception as exc:
        logger.warning("Database startup schema check deferred: %s", exc)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _ensure_database_schema()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Preserve existing root endpoints (/health, /health/databases, /documents/parse)
app.include_router(legacy_router)

# Mount integrated AgriAI API under /api
app.include_router(api_router, prefix=settings.API_PREFIX)

logger.info("%s backend initialized (env=%s)", settings.APP_NAME, settings.APP_ENV)

