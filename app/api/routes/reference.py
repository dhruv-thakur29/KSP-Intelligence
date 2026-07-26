"""
API routes for the reference/lookup models: District, PoliceStation,
CrimeCategory.

Every handler delegates to a service (via `app.api.deps`) and returns
either an ORM instance or a list of them; FastAPI validates/serializes
the return value against `response_model` using each schema's
`ConfigDict(from_attributes=True)`. Handlers never import or touch a
repository directly. `LookupError`/`ValueError` raised by the service
layer are translated to 404/400 responses by the global exception
handlers registered in `app/main.py` — not caught here.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from app.auth.dependencies import CurrentUserDep

from app.api.deps import (
    get_crime_category_service,
    get_district_service,
    get_police_station_service,
)
from app.schemas.reference import (
    CrimeCategoryCreate,
    CrimeCategoryResponse,
    CrimeCategoryUpdate,
    DistrictCreate,
    DistrictResponse,
    DistrictUpdate,
    PoliceStationCreate,
    PoliceStationResponse,
    PoliceStationUpdate,
)
from app.services.reference_service import (
    CrimeCategoryService,
    DistrictService,
    PoliceStationService,
)

router = APIRouter()

DistrictServiceDep = Annotated[DistrictService, Depends(get_district_service)]
PoliceStationServiceDep = Annotated[
    PoliceStationService, Depends(get_police_station_service)
]
CrimeCategoryServiceDep = Annotated[
    CrimeCategoryService, Depends(get_crime_category_service)
]


# --- District -----------------------------------------------------------


@router.post(
    "/districts",
    response_model=DistrictResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["districts"],
)
async def create_district(payload: DistrictCreate, service: DistrictServiceDep, current_user: CurrentUserDep):
    """Create a new District."""
    return await service.create_district(payload)


@router.get(
    "/districts", response_model=list[DistrictResponse], tags=["districts"]
)
async def list_districts(
    service: DistrictServiceDep,
    limit: Annotated[int | None, Query(ge=1)] = None,
    offset: Annotated[int | None, Query(ge=0)] = None,
):
    """List all districts, with optional pagination."""
    return await service.list_districts(limit=limit, offset=offset)


@router.get(
    "/districts/{district_id}",
    response_model=DistrictResponse,
    tags=["districts"],
)
async def get_district(district_id: uuid.UUID, service: DistrictServiceDep):
    """Fetch a single District by id."""
    return await service.get_district(district_id)


@router.patch(
    "/districts/{district_id}",
    response_model=DistrictResponse,
    tags=["districts"],
)
async def update_district(
    district_id: uuid.UUID, payload: DistrictUpdate, service: DistrictServiceDep, current_user: CurrentUserDep
):
    """Apply a partial update to a District."""
    return await service.update_district(district_id, payload)


@router.delete(
    "/districts/{district_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["districts"],
)
async def delete_district(district_id: uuid.UUID, service: DistrictServiceDep, current_user: CurrentUserDep):
    """Delete a District."""
    await service.delete_district(district_id)


@router.get(
    "/districts/{district_id}/police-stations",
    response_model=list[PoliceStationResponse],
    tags=["districts", "police-stations"],
)
async def list_police_stations_by_district(
    district_id: uuid.UUID, service: PoliceStationServiceDep
):
    """List all police stations belonging to a given district."""
    return await service.list_by_district(district_id)


# --- PoliceStation --------------------------------------------------------


@router.post(
    "/police-stations",
    response_model=PoliceStationResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["police-stations"],
)
async def create_police_station(
    payload: PoliceStationCreate, service: PoliceStationServiceDep, current_user: CurrentUserDep
):
    """Create a new PoliceStation."""
    return await service.create_police_station(payload)


@router.get(
    "/police-stations",
    response_model=list[PoliceStationResponse],
    tags=["police-stations"],
)
async def list_police_stations(
    service: PoliceStationServiceDep,
    limit: Annotated[int | None, Query(ge=1)] = None,
    offset: Annotated[int | None, Query(ge=0)] = None,
):
    """List all police stations, with optional pagination."""
    return await service.list_police_stations(limit=limit, offset=offset)


@router.get(
    "/police-stations/{station_id}",
    response_model=PoliceStationResponse,
    tags=["police-stations"],
)
async def get_police_station(
    station_id: uuid.UUID, service: PoliceStationServiceDep
):
    """Fetch a single PoliceStation by id."""
    return await service.get_police_station(station_id)


@router.patch(
    "/police-stations/{station_id}",
    response_model=PoliceStationResponse,
    tags=["police-stations"],
)
async def update_police_station(
    station_id: uuid.UUID,
    payload: PoliceStationUpdate,
    service: PoliceStationServiceDep,
 current_user: CurrentUserDep,):
    """Apply a partial update to a PoliceStation."""
    return await service.update_police_station(station_id, payload)


@router.delete(
    "/police-stations/{station_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["police-stations"],
)
async def delete_police_station(
    station_id: uuid.UUID, service: PoliceStationServiceDep, current_user: CurrentUserDep
):
    """Delete a PoliceStation."""
    await service.delete_police_station(station_id)


# --- CrimeCategory --------------------------------------------------------


@router.post(
    "/crime-categories",
    response_model=CrimeCategoryResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["crime-categories"],
)
async def create_crime_category(
    payload: CrimeCategoryCreate, service: CrimeCategoryServiceDep, current_user: CurrentUserDep
):
    """Create a new CrimeCategory."""
    return await service.create_crime_category(payload)


@router.get(
    "/crime-categories",
    response_model=list[CrimeCategoryResponse],
    tags=["crime-categories"],
)
async def list_crime_categories(
    service: CrimeCategoryServiceDep,
    severity: Annotated[str | None, Query()] = None,
    limit: Annotated[int | None, Query(ge=1)] = None,
    offset: Annotated[int | None, Query(ge=0)] = None,
):
    """List crime categories, optionally filtered by severity tier."""
    if severity is not None:
        return await service.list_by_severity(severity)
    return await service.list_crime_categories(limit=limit, offset=offset)


@router.get(
    "/crime-categories/{category_id}",
    response_model=CrimeCategoryResponse,
    tags=["crime-categories"],
)
async def get_crime_category(
    category_id: uuid.UUID, service: CrimeCategoryServiceDep
):
    """Fetch a single CrimeCategory by id."""
    return await service.get_crime_category(category_id)


@router.patch(
    "/crime-categories/{category_id}",
    response_model=CrimeCategoryResponse,
    tags=["crime-categories"],
)
async def update_crime_category(
    category_id: uuid.UUID,
    payload: CrimeCategoryUpdate,
    service: CrimeCategoryServiceDep,
 current_user: CurrentUserDep,):
    """Apply a partial update to a CrimeCategory."""
    return await service.update_crime_category(category_id, payload)


@router.delete(
    "/crime-categories/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["crime-categories"],
)
async def delete_crime_category(
    category_id: uuid.UUID, service: CrimeCategoryServiceDep, current_user: CurrentUserDep
):
    """Delete a CrimeCategory."""
    await service.delete_crime_category(category_id)