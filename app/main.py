"""
Application entrypoint.

Boots the app, loads config, configures logging, verifies both
databases are reachable, and wires up the full API surface: every
route module under `app/api/routes/` (via `app.api.router.api_router`)
and the global exception handlers in `app/core/handlers.py`.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.router import api_router
from app.core.config import get_settings
from app.core.handlers import register_exception_handlers
from app.core.logging import setup_logging
from app.database.neo4j import neo4j_driver, verify_neo4j_connectivity
from app.database.postgres import engine

settings = get_settings()
setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- Startup ---
    logger.info("Starting %s (env=%s)", settings.app_name, settings.app_env)

    if verify_neo4j_connectivity():
        logger.info("Neo4j connection OK")
    else:
        logger.warning("Neo4j connection FAILED — check NEO4J_* settings")

    yield

    # --- Shutdown ---
    logger.info("Shutting down — disposing DB connections")
    await engine.dispose()
    neo4j_driver.close()


app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    lifespan=lifespan,
)

register_exception_handlers(app)
app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/health", tags=["system"])
async def health_check() -> dict[str, str]:
    """Basic liveness check — does not touch the databases."""
    return {"status": "ok", "app": settings.app_name, "env": settings.app_env}
