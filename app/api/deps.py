"""
Shared FastAPI dependencies.

Every route module under `app/api/routes/` imports its service
dependencies from here rather than constructing a service directly, so
there is exactly one place that wires "request -> AsyncSession ->
service instance". Each `get_*_service` dependency is a thin factory
that takes the request-scoped session from `get_db` (see
`app/database/postgres.py`) and hands back a fresh service instance —
services are cheap, stateless wrappers around a session, so there is no
benefit to caching or reusing them across requests.
"""

from typing import Annotated

from fastapi import Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.postgres import get_db
from app.services.association_service import (
    FIRAccusedService,
    FIRCategoryService,
    FIRVictimService,
    InvestigationAssignmentService,
)
from app.services.case_service import (
    CrimeRecordService,
    CrimeTimelineEventService,
    EvidenceService,
)
from app.services.fir_service import FIRService
from app.services.person_service import (
    CriminalDetailService,
    OfficerDetailService,
    PersonService,
    VictimDetailService,
)
from app.services.reference_service import (
    CrimeCategoryService,
    DistrictService,
    PoliceStationService,
)

# --- Session --------------------------------------------------------------

# Re-exported under this module so every dependency a route needs —
# session included — can be imported from the single `app.api.deps`
# surface, rather than routes reaching into `app.database.postgres`
# directly.
SessionDep = Annotated[AsyncSession, Depends(get_db)]


# --- Pagination -------------------------------------------------------------


class PaginationParams:
    """
    Common `limit`/`offset` query parameters.

    Not every route accepts pagination the same way some already declare
    their own `limit`/`offset` query params inline (see
    `app/api/routes/reference.py`) — this dependency exists for any
    *new* route that wants the same shape without repeating the
    `Annotated[int | None, Query(...)]` boilerplate.
    """

    def __init__(
        self,
        limit: Annotated[int | None, Query(ge=1, le=500)] = None,
        offset: Annotated[int | None, Query(ge=0)] = None,
    ) -> None:
        self.limit = limit
        self.offset = offset


PaginationDep = Annotated[PaginationParams, Depends(PaginationParams)]


# --- Reference services -----------------------------------------------------


def get_district_service(session: SessionDep) -> DistrictService:
    return DistrictService(session)


def get_police_station_service(session: SessionDep) -> PoliceStationService:
    return PoliceStationService(session)


def get_crime_category_service(session: SessionDep) -> CrimeCategoryService:
    return CrimeCategoryService(session)


# --- Person services ---------------------------------------------------------


def get_person_service(session: SessionDep) -> PersonService:
    return PersonService(session)


def get_officer_detail_service(session: SessionDep) -> OfficerDetailService:
    return OfficerDetailService(session)


def get_criminal_detail_service(session: SessionDep) -> CriminalDetailService:
    return CriminalDetailService(session)


def get_victim_detail_service(session: SessionDep) -> VictimDetailService:
    return VictimDetailService(session)


# --- FIR service --------------------------------------------------------------


def get_fir_service(session: SessionDep) -> FIRService:
    return FIRService(session)


# --- Case services -------------------------------------------------------------


def get_crime_record_service(session: SessionDep) -> CrimeRecordService:
    return CrimeRecordService(session)


def get_crime_timeline_event_service(
    session: SessionDep,
) -> CrimeTimelineEventService:
    return CrimeTimelineEventService(session)


def get_evidence_service(session: SessionDep) -> EvidenceService:
    return EvidenceService(session)


# --- Association services -------------------------------------------------------


def get_fir_accused_service(session: SessionDep) -> FIRAccusedService:
    return FIRAccusedService(session)


def get_fir_victim_service(session: SessionDep) -> FIRVictimService:
    return FIRVictimService(session)


def get_fir_category_service(session: SessionDep) -> FIRCategoryService:
    return FIRCategoryService(session)


def get_investigation_assignment_service(
    session: SessionDep,
) -> InvestigationAssignmentService:
    return InvestigationAssignmentService(session)
