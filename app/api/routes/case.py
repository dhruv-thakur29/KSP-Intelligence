"""
API routes for the case-management models: CrimeRecord,
CrimeTimelineEvent, Evidence.

`POST /crime-records/{case_id}/close` is a distinct action route (not a
PATCH) because closing a case is a business operation with a side
effect (`closed_date` gets stamped server-side) — see
`CrimeRecordService.close_case` — not a plain field edit.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from app.auth.dependencies import CurrentUserDep

from app.api.deps import (
    get_crime_record_service,
    get_crime_timeline_event_service,
    get_evidence_service,
)
from app.schemas.case import (
    CrimeRecordCreate,
    CrimeRecordResponse,
    CrimeRecordUpdate,
    CrimeRecordWithDetailsResponse,
    CrimeTimelineEventCreate,
    CrimeTimelineEventResponse,
    CrimeTimelineEventUpdate,
    EvidenceCreate,
    EvidenceResponse,
    EvidenceUpdate,
)
from app.services.case_service import (
    CrimeRecordService,
    CrimeTimelineEventService,
    EvidenceService,
)

router = APIRouter()

CrimeRecordServiceDep = Annotated[
    CrimeRecordService, Depends(get_crime_record_service)
]
CrimeTimelineEventServiceDep = Annotated[
    CrimeTimelineEventService, Depends(get_crime_timeline_event_service)
]
EvidenceServiceDep = Annotated[EvidenceService, Depends(get_evidence_service)]


# --- CrimeRecord --------------------------------------------------------


@router.post(
    "/crime-records",
    response_model=CrimeRecordResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["crime-records"],
)
async def create_crime_record(
    payload: CrimeRecordCreate, service: CrimeRecordServiceDep, current_user: CurrentUserDep
):
    """Open a CrimeRecord against an FIR (district auto-derived if omitted)."""
    return await service.create_crime_record(payload)


@router.get(
    "/crime-records",
    response_model=list[CrimeRecordResponse],
    tags=["crime-records"],
)
async def list_crime_records(
    service: CrimeRecordServiceDep,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    limit: Annotated[int | None, Query(ge=1)] = None,
    offset: Annotated[int | None, Query(ge=0)] = None,
):
    """List cases, optionally filtered by lifecycle status."""
    if status_filter is not None:
        return await service.list_by_status(status_filter)
    return await service.list_cases(limit=limit, offset=offset)


@router.get(
    "/districts/{district_id}/crime-records",
    response_model=list[CrimeRecordResponse],
    tags=["crime-records"],
)
async def list_crime_records_by_district(
    district_id: uuid.UUID, service: CrimeRecordServiceDep
):
    """List cases attributed to a given district."""
    return await service.list_by_district(district_id)


@router.get(
    "/crime-records/{case_id}",
    response_model=CrimeRecordResponse,
    tags=["crime-records"],
)
async def get_crime_record(case_id: uuid.UUID, service: CrimeRecordServiceDep):
    """Fetch a single CrimeRecord by id."""
    return await service.get_case(case_id)


@router.get(
    "/crime-records/{case_id}/details",
    response_model=CrimeRecordWithDetailsResponse,
    tags=["crime-records"],
)
async def get_crime_record_with_details(
    case_id: uuid.UUID, service: CrimeRecordServiceDep
):
    """Fetch a CrimeRecord with its FIR, timeline, and evidence eagerly loaded."""
    return await service.get_case_with_details(case_id)


@router.patch(
    "/crime-records/{case_id}",
    response_model=CrimeRecordResponse,
    tags=["crime-records"],
)
async def update_crime_record(
    case_id: uuid.UUID, payload: CrimeRecordUpdate, service: CrimeRecordServiceDep, current_user: CurrentUserDep
):
    """Apply a partial field update to a CrimeRecord (not for closing — see below)."""
    return await service.update_case(case_id, payload)


@router.post(
    "/crime-records/{case_id}/close",
    response_model=CrimeRecordResponse,
    tags=["crime-records"],
)
async def close_crime_record(case_id: uuid.UUID, service: CrimeRecordServiceDep, current_user: CurrentUserDep):
    """Close a case: sets status to 'closed' and stamps closed_date."""
    return await service.close_case(case_id)


@router.delete(
    "/crime-records/{case_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["crime-records"],
)
async def delete_crime_record(case_id: uuid.UUID, service: CrimeRecordServiceDep, current_user: CurrentUserDep):
    """Delete a CrimeRecord (cascades to its timeline events and evidence)."""
    await service.delete_case(case_id)


# --- CrimeTimelineEvent -------------------------------------------------


@router.post(
    "/timeline-events",
    response_model=CrimeTimelineEventResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["timeline-events"],
)
async def create_timeline_event(
    payload: CrimeTimelineEventCreate, service: CrimeTimelineEventServiceDep, current_user: CurrentUserDep
):
    """Add a timeline event to a case."""
    return await service.create_event(payload)


@router.get(
    "/timeline-events",
    response_model=list[CrimeTimelineEventResponse],
    tags=["timeline-events"],
)
async def list_timeline_events_by_type(
    service: CrimeTimelineEventServiceDep,
    event_type: Annotated[str, Query()],
):
    """List timeline events of a given type, across cases."""
    return await service.list_by_event_type(event_type)


@router.get(
    "/crime-records/{case_id}/timeline",
    response_model=list[CrimeTimelineEventResponse],
    tags=["timeline-events"],
)
async def get_case_timeline(case_id: uuid.UUID, service: CrimeTimelineEventServiceDep):
    """A case's full timeline, oldest first."""
    return await service.get_case_timeline(case_id)


@router.get(
    "/timeline-events/{event_id}",
    response_model=CrimeTimelineEventResponse,
    tags=["timeline-events"],
)
async def get_timeline_event(
    event_id: uuid.UUID, service: CrimeTimelineEventServiceDep
):
    """Fetch a single CrimeTimelineEvent by id."""
    return await service.get_event(event_id)


@router.patch(
    "/timeline-events/{event_id}",
    response_model=CrimeTimelineEventResponse,
    tags=["timeline-events"],
)
async def update_timeline_event(
    event_id: uuid.UUID,
    payload: CrimeTimelineEventUpdate,
    service: CrimeTimelineEventServiceDep,
 current_user: CurrentUserDep,):
    """Apply a partial update to a CrimeTimelineEvent."""
    return await service.update_event(event_id, payload)


@router.delete(
    "/timeline-events/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["timeline-events"],
)
async def delete_timeline_event(
    event_id: uuid.UUID, service: CrimeTimelineEventServiceDep, current_user: CurrentUserDep
):
    """Delete a CrimeTimelineEvent."""
    await service.delete_event(event_id)


# --- Evidence -------------------------------------------------------------


@router.post(
    "/evidence",
    response_model=EvidenceResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["evidence"],
)
async def create_evidence(payload: EvidenceCreate, service: EvidenceServiceDep, current_user: CurrentUserDep):
    """Log an evidence item against a case."""
    return await service.create_evidence(payload)


@router.get(
    "/crime-records/{case_id}/evidence",
    response_model=list[EvidenceResponse],
    tags=["evidence"],
)
async def get_case_evidence(case_id: uuid.UUID, service: EvidenceServiceDep):
    """All evidence items collected for a given case."""
    return await service.get_case_evidence(case_id)


@router.get(
    "/officer-details/{officer_person_id}/evidence-collected",
    response_model=list[EvidenceResponse],
    tags=["evidence"],
)
async def list_evidence_by_collecting_officer(
    officer_person_id: uuid.UUID, service: EvidenceServiceDep
):
    """All evidence items collected by a given officer, across cases."""
    return await service.list_by_collecting_officer(officer_person_id)


@router.get(
    "/evidence/{evidence_id}", response_model=EvidenceResponse, tags=["evidence"]
)
async def get_evidence(evidence_id: uuid.UUID, service: EvidenceServiceDep):
    """Fetch a single Evidence item by id."""
    return await service.get_evidence(evidence_id)


@router.patch(
    "/evidence/{evidence_id}", response_model=EvidenceResponse, tags=["evidence"]
)
async def update_evidence(
    evidence_id: uuid.UUID, payload: EvidenceUpdate, service: EvidenceServiceDep, current_user: CurrentUserDep
):
    """Apply a partial update to an Evidence item."""
    return await service.update_evidence(evidence_id, payload)


@router.delete(
    "/evidence/{evidence_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["evidence"],
)
async def delete_evidence(evidence_id: uuid.UUID, service: EvidenceServiceDep, current_user: CurrentUserDep):
    """Delete an Evidence item."""
    await service.delete_evidence(evidence_id)