"""
GraphService: thin wrapper around the Neo4j driver for writing graph
nodes/relationships that mirror the Postgres domain models.

Mirrors the shape of `app/repositories/base.py`: each method issues one
Cypher statement and returns its result, with no business rules — those
belong in `app.services` (or a future `app.neo4j`-aware service), not
here. Every write runs through `session.execute_write`, the neo4j
driver's recommended pattern for write transactions (it retries
automatically on transient cluster errors), even though
`app.database.neo4j.get_neo4j_session` — the FastAPI-facing dependency
— currently hands out a plain `Session` for reads. This module manages
its own sessions from `app.neo4j.driver.get_driver()` instead, since it
runs outside the request cycle (see that module's docstring).

Only node/relationship *writes* are implemented this phase, per scope
— no reads, no analytics queries.
"""

import logging
from typing import Any

from neo4j import Record

from app.neo4j.driver import get_driver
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

logger = logging.getLogger(__name__)

# Maps a relationship "kind" to its Cypher constant, so
# `create_relationship` stays one generic entry point instead of one
# bespoke method per relationship type.
_RELATIONSHIP_QUERIES: dict[str, str] = {
    "INVESTIGATES": CREATE_INVESTIGATES,
    "ACCUSED": CREATE_ACCUSED,
    "VICTIM": CREATE_VICTIM,
    "REGISTERED_AT": CREATE_REGISTERED_AT,
    "BASED_ON": CREATE_BASED_ON,
    "ASSIGNED_TO": CREATE_ASSIGNED_TO,
    "HAS_CATEGORY": CREATE_HAS_CATEGORY,
}


class GraphService:
    """Node/relationship write operations against the Neo4j graph."""

    def create_person_node(
        self,
        *,
        id: str,
        full_name: str,
        gender: str | None = None,
        national_id_number: str | None = None,
        photo_url: str | None = None,
    ) -> Record | None:
        """Create or update a :Person node, keyed by its Postgres id."""
        return self._run_write(
            CREATE_PERSON,
            id=id,
            full_name=full_name,
            gender=gender,
            national_id_number=national_id_number,
            photo_url=photo_url,
        )

    def create_station_node(
        self,
        *,
        id: str,
        name: str,
        jurisdiction_area: str | None = None,
        district_id: str | None = None,
    ) -> Record | None:
        """Create or update a :PoliceStation node, keyed by its Postgres id."""
        return self._run_write(
            CREATE_STATION,
            id=id,
            name=name,
            jurisdiction_area=jurisdiction_area,
            district_id=district_id,
        )

    def create_fir_node(
        self,
        *,
        id: str,
        fir_number: str,
        date_filed: str,
        station_id: str,
    ) -> Record | None:
        """Create or update an :FIR node, keyed by its Postgres id."""
        return self._run_write(
            CREATE_FIR,
            id=id,
            fir_number=fir_number,
            date_filed=date_filed,
            station_id=station_id,
        )

    def create_case_node(
        self,
        *,
        id: str,
        status: str,
        opened_date: str,
        closed_date: str | None = None,
        district_id: str | None = None,
    ) -> Record | None:
        """Create or update a :Case node, keyed by its Postgres id."""
        return self._run_write(
            CREATE_CASE,
            id=id,
            status=status,
            opened_date=opened_date,
            closed_date=closed_date,
            district_id=district_id,
        )

    def create_category_node(
        self,
        *,
        id: str,
        code: str,
        name: str,
        severity: str,
    ) -> Record | None:
        """Create or update a :CrimeCategory node, keyed by its Postgres id."""
        return self._run_write(
            CREATE_CRIME_CATEGORY,
            id=id,
            code=code,
            name=name,
            severity=severity,
        )

    def create_relationship(self, kind: str, **params: Any) -> Record | None:
        """
        Create or update a relationship between two already-created
        nodes.

        `kind` selects the Cypher query from `_RELATIONSHIP_QUERIES` —
        one of "INVESTIGATES", "ACCUSED", "VICTIM", "REGISTERED_AT",
        "BASED_ON", "ASSIGNED_TO", "HAS_CATEGORY". `params` are passed
        straight through as that query's bind parameters (e.g.
        `officer_id=..., case_id=..., role=...` for "INVESTIGATES").
        """
        try:
            query = _RELATIONSHIP_QUERIES[kind]
        except KeyError:
            raise ValueError(
                f"Unknown relationship kind {kind!r}; expected one of "
                f"{sorted(_RELATIONSHIP_QUERIES)}"
            ) from None
        return self._run_write(query, **params)

    def _run_write(self, query: str, **params: Any) -> Record | None:
        """Run a single Cypher write statement and return its first record."""
        driver = get_driver()
        with driver.session() as session:
            return session.execute_write(lambda tx: tx.run(query, **params).single())