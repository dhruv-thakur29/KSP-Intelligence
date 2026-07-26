"""
Synchronization helpers: Postgres ORM instance -> Neo4j graph node/edge.

Each `sync_*` function takes an already-loaded SQLAlchemy ORM object (as
returned by the corresponding repository/service) and writes the
matching Neo4j node and/or relationship via `GraphService`. Every
function is called by `app.services.*` *after* the Postgres write has
already succeeded (see each service module) — this module never queries
Postgres itself and never runs before the Postgres operation it mirrors.

All failures are caught and logged here, not left to callers: every
`sync_*` function routes its `GraphService` calls through `_safe_sync`,
which never raises. Postgres is the system of record and Neo4j is
treated as eventually consistent, per the synchronization architecture
rules — a Neo4j outage or query error must never fail the API request
or roll back the Postgres transaction that already committed the data.
Callers (the service layer) can therefore call `sync_person(person)`
etc. as a plain fire-and-forget statement, with no try/except of their
own.
"""

import logging

from app.models.associations import (
    FIRAccused,
    FIRCategory,
    FIRVictim,
    InvestigationAssignment,
)
from app.models.case import CrimeRecord
from app.models.fir import FIR
from app.models.person import Person
from app.models.reference import CrimeCategory, PoliceStation
from app.neo4j.graph_service import GraphService

logger = logging.getLogger(__name__)

_graph_service = GraphService()


def _safe_sync(fn, /, **kwargs) -> None:
    """
    Run one `GraphService` write, catching and logging any failure
    instead of letting it propagate.

    Postgres has already succeeded by the time any `sync_*` function is
    called (see module docstring), so a failure here is purely a graph-
    sync failure — it must never roll back or fail the Postgres
    operation, and never reach the API layer. Logged at WARNING with
    exception details so it's visible in the existing logs without
    treating it as a request-breaking error.
    """
    try:
        fn(**kwargs)
    except Exception:  # noqa: BLE001 — deliberate catch-all, see docstring
        logger.warning("Neo4j synchronization failed", exc_info=True)


# --- Node syncs -----------------------------------------------------------


def sync_person(person: Person) -> None:
    """Create/update the :Person node for a Person ORM instance."""
    _safe_sync(
        _graph_service.create_person_node,
        id=str(person.id),
        full_name=person.full_name,
        gender=person.gender.value if person.gender is not None else None,
        national_id_number=person.national_id_number,
        photo_url=person.photo_url,
    )


def sync_station(station: PoliceStation) -> None:
    """Create/update the :PoliceStation node for a PoliceStation ORM instance."""
    _safe_sync(
        _graph_service.create_station_node,
        id=str(station.id),
        name=station.name,
        jurisdiction_area=station.jurisdiction_area,
        district_id=str(station.district_id),
    )


def sync_fir(fir: FIR) -> None:
    """
    Create/update the :FIR node for an FIR ORM instance, and the
    (FIR)-[:REGISTERED_AT]->(PoliceStation) edge to its filing station.
    """
    _safe_sync(
        _graph_service.create_fir_node,
        id=str(fir.id),
        fir_number=fir.fir_number,
        date_filed=fir.date_filed.isoformat(),
        station_id=str(fir.station_id),
    )
    _safe_sync(
        _graph_service.create_relationship,
        kind="REGISTERED_AT",
        fir_id=str(fir.id),
        station_id=str(fir.station_id),
    )


def sync_case(case: CrimeRecord) -> None:
    """
    Create/update the :Case node for a CrimeRecord ORM instance, and the
    (Case)-[:BASED_ON]->(FIR) edge to the FIR it was opened against.
    """
    _safe_sync(
        _graph_service.create_case_node,
        id=str(case.id),
        status=case.status,
        opened_date=case.opened_date.isoformat(),
        closed_date=case.closed_date.isoformat() if case.closed_date else None,
        district_id=str(case.district_id),
    )
    _safe_sync(
        _graph_service.create_relationship,
        kind="BASED_ON",
        case_id=str(case.id),
        fir_id=str(case.fir_id),
    )


def sync_crime_category(category: CrimeCategory) -> None:
    """
    Create/update the :CrimeCategory node for a CrimeCategory ORM
    instance. Nodes only — the (Case)-[:HAS_CATEGORY]->(CrimeCategory)
    edge is created separately by `sync_fir_category`, once a case
    actually exists for the FIR the category was filed under.
    """
    _safe_sync(
        _graph_service.create_category_node,
        id=str(category.id),
        code=category.code,
        name=category.name,
        severity=category.severity,
    )


# --- Relationship syncs -----------------------------------------------


def sync_accused(fir_accused: FIRAccused) -> None:
    """Create/update the (Person)-[:ACCUSED_IN]->(FIR) edge for an FIRAccused row."""
    _safe_sync(
        _graph_service.create_relationship,
        kind="ACCUSED",
        person_id=str(fir_accused.person_id),
        fir_id=str(fir_accused.fir_id),
        arrest_status=fir_accused.arrest_status,
    )


def sync_victim(fir_victim: FIRVictim) -> None:
    """Create/update the (Person)-[:VICTIM_OF]->(FIR) edge for an FIRVictim row."""
    _safe_sync(
        _graph_service.create_relationship,
        kind="VICTIM",
        person_id=str(fir_victim.person_id),
        fir_id=str(fir_victim.fir_id),
        is_complainant=fir_victim.is_complainant,
    )


def sync_investigation_assignment(assignment: InvestigationAssignment) -> None:
    """
    Create/update the (OfficerDetail person)-[:INVESTIGATES]->(Case)
    edge for an InvestigationAssignment row.
    """
    _safe_sync(
        _graph_service.create_relationship,
        kind="INVESTIGATES",
        officer_id=str(assignment.officer_person_id),
        case_id=str(assignment.case_id),
        role=assignment.role,
    )


def sync_fir_category(fir_category: FIRCategory, *, case_id: str | None) -> None:
    """
    Create/update the (Case)-[:HAS_CATEGORY]->(CrimeCategory) edge for
    an FIRCategory row.

    FIRCategory associates an offence category with an *FIR*, not a
    Case (see `app/models/associations.py`), but the required graph
    edge is Case -> CrimeCategory — so the caller (`FIRCategoryService`)
    resolves the FIR's CrimeRecord, if one exists yet, and passes its id
    in as `case_id`. When no CrimeRecord has been opened against the FIR
    yet, `case_id` is `None` and this is a no-op: there is nothing to
    link the category to until a case exists, and Neo4j sync is
    eventually consistent, so a later `sync_case` + re-sync of this
    FIRCategory (e.g. via an update) will pick it up.
    """
    if case_id is None:
        return
    _safe_sync(
        _graph_service.create_relationship,
        kind="HAS_CATEGORY",
        case_id=case_id,
        category_id=str(fir_category.category_id),
    )