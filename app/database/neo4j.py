"""
Neo4j connection setup.

The official neo4j driver manages its own connection pool internally,
so — unlike Postgres — we keep a single module-level Driver for the
whole process and hand out lightweight Sessions per request.
"""

import logging
from collections.abc import Generator

from neo4j import Driver, GraphDatabase, Session

from app.core.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()

neo4j_driver: Driver = GraphDatabase.driver(
    settings.neo4j_uri,
    auth=(settings.neo4j_user, settings.neo4j_password),
)


def get_neo4j_session() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a request-scoped Neo4j session."""
    session = neo4j_driver.session()
    try:
        yield session
    finally:
        session.close()


def verify_neo4j_connectivity() -> bool:
    """Used at startup to confirm Neo4j is reachable; does not raise."""
    try:
        neo4j_driver.verify_connectivity()
        return True
    except Exception as exc:  # noqa: BLE001 — startup check, log and continue
        logger.error("Neo4j connectivity check failed: %s", exc)
        return False
