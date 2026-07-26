"""
Public Neo4j integration API.

Re-exports the driver singleton, GraphService, query constants, and
sync helpers so callers can do
`from app.neo4j import get_driver, GraphService, sync_person` instead of
reaching into each submodule — same pattern as `app/models/__init__.py`.

Nothing here runs on import: `get_driver()` is lazy (see `driver.py`),
and the `sync_*` functions only run when the service layer calls them
after a successful Postgres write (see `app/neo4j/sync.py` and the
`app/services/*.py` call sites).
"""

from app.neo4j.driver import close_driver, get_driver
from app.neo4j.graph_queries import (
    CREATE_ACCUSED,
    CREATE_ASSIGNED_TO,
    CREATE_BASED_ON,
    CREATE_CASE,
    CREATE_CRIME_CATEGORY,
    CREATE_FIR,
    CREATE_HAS_CATEGORY,
    CREATE_INVESTIGATES,
    CREATE_PERSON,
    CREATE_REGISTERED_AT,
    CREATE_STATION,
    CREATE_VICTIM,
)
from app.neo4j.graph_service import GraphService
from app.neo4j.sync import (
    sync_accused,
    sync_case,
    sync_crime_category,
    sync_fir,
    sync_fir_category,
    sync_investigation_assignment,
    sync_person,
    sync_station,
    sync_victim,
)

__all__ = [
    "get_driver",
    "close_driver",
    "GraphService",
    "sync_person",
    "sync_station",
    "sync_fir",
    "sync_case",
    "sync_crime_category",
    "sync_accused",
    "sync_victim",
    "sync_investigation_assignment",
    "sync_fir_category",
    "CREATE_PERSON",
    "CREATE_STATION",
    "CREATE_FIR",
    "CREATE_CASE",
    "CREATE_CRIME_CATEGORY",
    "CREATE_INVESTIGATES",
    "CREATE_ACCUSED",
    "CREATE_VICTIM",
    "CREATE_REGISTERED_AT",
    "CREATE_BASED_ON",
    "CREATE_ASSIGNED_TO",
    "CREATE_HAS_CATEGORY",
]