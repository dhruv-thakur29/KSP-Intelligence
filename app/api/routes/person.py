"""
API routes for the Person aggregate: Person, OfficerDetail,
CriminalDetail, VictimDetail.

Static-path routes (e.g. `/persons/search`, `/victim-details/vulnerable`)
are declared before their `/{param}` siblings so FastAPI's ordered route
matching resolves them correctly. Handlers delegate to a service and
return ORM instances / lists for `response_model` to serialize — see
`app/api/routes/reference.py`'s module docstring for the full rationale.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from app.auth.dependencies import CurrentUserDep

from app.api.deps import (
    get_criminal_detail_service,
    get_officer_detail_service,
    get_person_service,
    get_victim_detail_service,
)
from app.schemas.person import (
    CriminalDetailCreate,
    CriminalDetailResponse,
    CriminalDetailUpdate,
    OfficerDetailCreate,
    OfficerDetailResponse,
    OfficerDetailUpdate,
    PersonCreate,
    PersonResponse,
    PersonUpdate,
    PersonWithDetailsResponse,
    VictimDetailCreate,
    VictimDetailResponse,
    VictimDetailUpdate,
)
from app.services.person_service import (
    CriminalDetailService,
    OfficerDetailService,
    PersonService,
    VictimDetailService,
)

router = APIRouter()

PersonServiceDep = Annotated[PersonService, Depends(get_person_service)]
OfficerDetailServiceDep = Annotated[
    OfficerDetailService, Depends(get_officer_detail_service)
]
CriminalDetailServiceDep = Annotated[
    CriminalDetailService, Depends(get_criminal_detail_service)
]
VictimDetailServiceDep = Annotated[
    VictimDetailService, Depends(get_victim_detail_service)
]


# --- Person ---------------------------------------------------------------


@router.post(
    "/persons",
    response_model=PersonResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["persons"],
)
async def create_person(payload: PersonCreate, service: PersonServiceDep, current_user: CurrentUserDep):
    """Create a new Person."""
    return await service.create_person(payload)


@router.get("/persons", response_model=list[PersonResponse], tags=["persons"])
async def list_persons(
    service: PersonServiceDep,
    search: Annotated[str | None, Query(description="Partial full_name match")] = None,
    limit: Annotated[int | None, Query(ge=1)] = None,
    offset: Annotated[int | None, Query(ge=0)] = None,
):
    """List persons, optionally filtered by a partial full_name match."""
    if search is not None:
        return await service.search_by_name(search)
    return await service.list_persons(limit=limit, offset=offset)


@router.get(
    "/persons/{person_id}", response_model=PersonResponse, tags=["persons"]
)
async def get_person(person_id: uuid.UUID, service: PersonServiceDep):
    """Fetch a single Person by id."""
    return await service.get_person(person_id)


@router.get(
    "/persons/{person_id}/details",
    response_model=PersonWithDetailsResponse,
    tags=["persons"],
)
async def get_person_with_details(person_id: uuid.UUID, service: PersonServiceDep):
    """Fetch a Person with officer/criminal/victim detail eagerly loaded."""
    return await service.get_person_with_details(person_id)


@router.patch(
    "/persons/{person_id}", response_model=PersonResponse, tags=["persons"]
)
async def update_person(
    person_id: uuid.UUID, payload: PersonUpdate, service: PersonServiceDep, current_user: CurrentUserDep
):
    """Apply a partial update to a Person."""
    return await service.update_person(person_id, payload)


@router.delete(
    "/persons/{person_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["persons"],
)
async def delete_person(person_id: uuid.UUID, service: PersonServiceDep, current_user: CurrentUserDep):
    """Delete a Person (cascades to its role-subtype records)."""
    await service.delete_person(person_id)


# --- OfficerDetail ----------------------------------------------------


@router.post(
    "/persons/{person_id}/officer-detail",
    response_model=OfficerDetailResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["officer-details"],
)
async def create_officer_detail(
    person_id: uuid.UUID,
    payload: OfficerDetailCreate,
    service: OfficerDetailServiceDep,
 current_user: CurrentUserDep,):
    """Attach an OfficerDetail role to a Person."""
    return await service.create_officer_detail(person_id, payload)


@router.get(
    "/officer-details/badge/{badge_number}",
    response_model=OfficerDetailResponse,
    tags=["officer-details"],
)
async def get_officer_detail_by_badge(
    badge_number: str, service: OfficerDetailServiceDep
):
    """Fetch an OfficerDetail by its unique badge number."""
    return await service.get_by_badge_number(badge_number)


@router.get(
    "/police-stations/{station_id}/officers",
    response_model=list[OfficerDetailResponse],
    tags=["officer-details"],
)
async def list_officers_by_station(
    station_id: uuid.UUID, service: OfficerDetailServiceDep
):
    """List officers currently posted to a given station."""
    return await service.list_by_station(station_id)


@router.get(
    "/persons/{person_id}/officer-detail",
    response_model=OfficerDetailResponse,
    tags=["officer-details"],
)
async def get_officer_detail(person_id: uuid.UUID, service: OfficerDetailServiceDep):
    """Fetch a Person's OfficerDetail."""
    return await service.get_officer_detail(person_id)


@router.patch(
    "/persons/{person_id}/officer-detail",
    response_model=OfficerDetailResponse,
    tags=["officer-details"],
)
async def update_officer_detail(
    person_id: uuid.UUID,
    payload: OfficerDetailUpdate,
    service: OfficerDetailServiceDep,
 current_user: CurrentUserDep,):
    """Apply a partial update to a Person's OfficerDetail."""
    return await service.update_officer_detail(person_id, payload)


@router.delete(
    "/persons/{person_id}/officer-detail",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["officer-details"],
)
async def delete_officer_detail(
    person_id: uuid.UUID, service: OfficerDetailServiceDep, current_user: CurrentUserDep
):
    """Remove the OfficerDetail role from a Person."""
    await service.delete_officer_detail(person_id)


# --- CriminalDetail ----------------------------------------------------


@router.post(
    "/persons/{person_id}/criminal-detail",
    response_model=CriminalDetailResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["criminal-details"],
)
async def create_criminal_detail(
    person_id: uuid.UUID,
    payload: CriminalDetailCreate,
    service: CriminalDetailServiceDep,
 current_user: CurrentUserDep,):
    """Attach a CriminalDetail role to a Person."""
    return await service.create_criminal_detail(person_id, payload)


@router.get(
    "/criminal-details",
    response_model=list[CriminalDetailResponse],
    tags=["criminal-details"],
)
async def list_criminal_details_by_risk(
    service: CriminalDetailServiceDep,
    risk_level: Annotated[str, Query()],
):
    """List CriminalDetail records at a given risk tier."""
    return await service.list_by_risk_level(risk_level)


@router.get(
    "/persons/{person_id}/criminal-detail",
    response_model=CriminalDetailResponse,
    tags=["criminal-details"],
)
async def get_criminal_detail(
    person_id: uuid.UUID, service: CriminalDetailServiceDep
):
    """Fetch a Person's CriminalDetail."""
    return await service.get_criminal_detail(person_id)


@router.patch(
    "/persons/{person_id}/criminal-detail",
    response_model=CriminalDetailResponse,
    tags=["criminal-details"],
)
async def update_criminal_detail(
    person_id: uuid.UUID,
    payload: CriminalDetailUpdate,
    service: CriminalDetailServiceDep,
 current_user: CurrentUserDep,):
    """Apply a partial update to a Person's CriminalDetail."""
    return await service.update_criminal_detail(person_id, payload)


@router.delete(
    "/persons/{person_id}/criminal-detail",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["criminal-details"],
)
async def delete_criminal_detail(
    person_id: uuid.UUID, service: CriminalDetailServiceDep, current_user: CurrentUserDep
):
    """Remove the CriminalDetail role from a Person."""
    await service.delete_criminal_detail(person_id)


# --- VictimDetail ----------------------------------------------------


@router.post(
    "/persons/{person_id}/victim-detail",
    response_model=VictimDetailResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["victim-details"],
)
async def create_victim_detail(
    person_id: uuid.UUID,
    payload: VictimDetailCreate,
    service: VictimDetailServiceDep,
 current_user: CurrentUserDep,):
    """Attach a VictimDetail role to a Person."""
    return await service.create_victim_detail(person_id, payload)


@router.get(
    "/victim-details/vulnerable",
    response_model=list[VictimDetailResponse],
    tags=["victim-details"],
)
async def list_vulnerable_victim_details(service: VictimDetailServiceDep):
    """List VictimDetail records flagged as vulnerable."""
    return await service.list_vulnerable()


@router.get(
    "/persons/{person_id}/victim-detail",
    response_model=VictimDetailResponse,
    tags=["victim-details"],
)
async def get_victim_detail(person_id: uuid.UUID, service: VictimDetailServiceDep):
    """Fetch a Person's VictimDetail."""
    return await service.get_victim_detail(person_id)


@router.patch(
    "/persons/{person_id}/victim-detail",
    response_model=VictimDetailResponse,
    tags=["victim-details"],
)
async def update_victim_detail(
    person_id: uuid.UUID,
    payload: VictimDetailUpdate,
    service: VictimDetailServiceDep,
 current_user: CurrentUserDep,):
    """Apply a partial update to a Person's VictimDetail."""
    return await service.update_victim_detail(person_id, payload)


@router.delete(
    "/persons/{person_id}/victim-detail",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["victim-details"],
)
async def delete_victim_detail(
    person_id: uuid.UUID, service: VictimDetailServiceDep, current_user: CurrentUserDep
):
    """Remove the VictimDetail role from a Person."""
    await service.delete_victim_detail(person_id)