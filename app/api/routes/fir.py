"""
API routes for the FIR model.

Static-path routes (`/firs/intake-queue`, `/firs/by-number/{fir_number}`)
are declared before `/firs/{fir_id}` so FastAPI's ordered route matching
resolves them correctly instead of treating "intake-queue" or
"by-number" as a `fir_id` path parameter.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from app.auth.dependencies import CurrentUserDep

from app.api.deps import get_fir_service
from app.schemas.case import FIRWithCaseResponse
from app.schemas.fir import FIRCreate, FIRResponse, FIRUpdate
from app.services.fir_service import FIRService

router = APIRouter()

FIRServiceDep = Annotated[FIRService, Depends(get_fir_service)]


@router.post(
    "/firs",
    response_model=FIRResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["firs"],
)
async def create_fir(payload: FIRCreate, service: FIRServiceDep, current_user: CurrentUserDep):
    """Register a new FIR."""
    return await service.create_fir(payload)


@router.get("/firs", response_model=list[FIRResponse], tags=["firs"])
async def list_firs(
    service: FIRServiceDep,
    limit: Annotated[int | None, Query(ge=1)] = None,
    offset: Annotated[int | None, Query(ge=0)] = None,
):
    """List all FIRs, with optional pagination."""
    return await service.list_firs(limit=limit, offset=offset)


@router.get(
    "/firs/intake-queue", response_model=list[FIRResponse], tags=["firs"]
)
async def list_fir_intake_queue(service: FIRServiceDep):
    """FIRs that have not yet had a CrimeRecord opened against them."""
    return await service.list_intake_queue()


@router.get(
    "/firs/by-number/{fir_number}", response_model=FIRResponse, tags=["firs"]
)
async def get_fir_by_number(fir_number: str, service: FIRServiceDep):
    """Fetch an FIR by its unique statutory FIR number."""
    return await service.get_fir_by_number(fir_number)


@router.get("/firs/{fir_id}", response_model=FIRResponse, tags=["firs"])
async def get_fir(fir_id: uuid.UUID, service: FIRServiceDep):
    """Fetch a single FIR by id."""
    return await service.get_fir(fir_id)


@router.get(
    "/firs/{fir_id}/with-case", response_model=FIRWithCaseResponse, tags=["firs"]
)
async def get_fir_with_case(fir_id: uuid.UUID, service: FIRServiceDep):
    """Fetch an FIR with its CrimeRecord eagerly loaded."""
    return await service.get_fir_with_case(fir_id)


@router.get(
    "/police-stations/{station_id}/firs",
    response_model=list[FIRResponse],
    tags=["firs"],
)
async def list_firs_by_station(station_id: uuid.UUID, service: FIRServiceDep):
    """List all FIRs registered at a given police station."""
    return await service.list_by_station(station_id)


@router.get(
    "/officer-details/{officer_person_id}/firs-filed",
    response_model=list[FIRResponse],
    tags=["firs"],
)
async def list_firs_by_filing_officer(
    officer_person_id: uuid.UUID, service: FIRServiceDep
):
    """List all FIRs filed by a given officer."""
    return await service.list_by_filing_officer(officer_person_id)


@router.patch("/firs/{fir_id}", response_model=FIRResponse, tags=["firs"])
async def update_fir(fir_id: uuid.UUID, payload: FIRUpdate, service: FIRServiceDep, current_user: CurrentUserDep):
    """Apply a partial update to an FIR."""
    return await service.update_fir(fir_id, payload)


@router.delete(
    "/firs/{fir_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["firs"]
)
async def delete_fir(fir_id: uuid.UUID, service: FIRServiceDep, current_user: CurrentUserDep):
    """Delete an FIR (rejected once it has an open CrimeRecord)."""
    await service.delete_fir(fir_id)