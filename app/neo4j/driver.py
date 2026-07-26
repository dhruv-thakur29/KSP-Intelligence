"""
Neo4j driver singleton for the graph sync/service layer.

Distinct from `app.database.neo4j`, which hands out request-scoped
Sessions to FastAPI routes via dependency injection (see that module's
docstring — it keeps a single module-level Driver created at import
time, since it's only ever used behind FastAPI's DI). This module backs
`app.neo4j.graph_service` and `app.neo4j.sync`, which run outside the
request/response cycle (sync jobs, scripts, future background tasks)
and have no FastAPI dependency to piggyback on, so they need their own
driver accessor — created lazily on first call rather than at import
time, so importing this module (or anything that imports it) never by
itself triggers a network connection.
"""

import logging

from neo4j import Driver, GraphDatabase

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_driver: Driver | None = None


def get_driver() -> Driver:
    """
    Return the process-wide Neo4j Driver, creating it on first call.

    `GraphDatabase.driver(...)` itself is lazy — it configures a
    connection pool but does not open a socket — so even this creation
    step does not connect; the first real connection happens when a
    caller runs a query against a session obtained from this driver.
    """
    global _driver
    if _driver is None:
        settings = get_settings()
        _driver = GraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_user, settings.neo4j_password),
        )
        logger.info("Neo4j driver initialized (uri=%s)", settings.neo4j_uri)
    return _driver


def close_driver() -> None:
    """Close the process-wide Neo4j Driver, if one was ever created."""
    global _driver
    if _driver is not None:
        _driver.close()
        _driver = None
        logger.info("Neo4j driver closed")