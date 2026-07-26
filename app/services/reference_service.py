"""
Services for the reference/lookup models: District, PoliceStation,
CrimeCategory.

Mirrors the pattern used by every other Phase 10 service module (see
`app/services/fir_service.py`): each service wraps the matching
repository, resolves foreign keys before writing, and enforces the
natural-key uniqueness constraints that live at the DB level so callers
get a clean `ValueError`/`LookupError` instead of an IntegrityError.

Raises only `LookupError` and `ValueError`, per the Phase 10 service
requirements.
"""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.reference import CrimeCategory, District, PoliceStation
from app.neo4j.sync import sync_crime_category, sync_station
from app.repositories.reference_repository import (
    CrimeCategoryRepository,
    DistrictRepository,
    PoliceStationRepository,
)
from app.schemas.reference import (
    CrimeCategoryCreate,
    CrimeCategoryUpdate,
    DistrictCreate,
    DistrictUpdate,
    PoliceStationCreate,
    PoliceStationUpdate,
)


class DistrictService:
    """Business logic for District."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.districts = DistrictRepository(session)

    async def create_district(self, payload: DistrictCreate) -> District:
        """Create a District, rejecting a duplicate `code` or `name` up front."""
        if await self.districts.get_by_code(payload.code) is not None:
            raise ValueError(f"District with code {payload.code!r} already exists")
        if await self.districts.get_by_name(payload.name) is not None:
            raise ValueError(f"District with name {payload.name!r} already exists")
        return await self.districts.create(**payload.model_dump(exclude_unset=True))

    async def get_district(self, district_id: uuid.UUID) -> District:
        """Fetch a District by id, raising if it does not exist."""
        district = await self.districts.get_by_pk(id=district_id)
        if district is None:
            raise LookupError(f"District {district_id} not found")
        return district

    async def list_districts(
        self, *, limit: int | None = None, offset: int | None = None
    ) -> list[District]:
        """List all districts, with optional pagination."""
        return list(await self.districts.get_all(limit=limit, offset=offset))

    async def update_district(
        self, district_id: uuid.UUID, payload: DistrictUpdate
    ) -> District:
        """Apply a partial update to a District, re-checking natural-key uniqueness."""
        district = await self.get_district(district_id)
        updates = payload.model_dump(exclude_unset=True)
        if "code" in updates and updates["code"] != district.code:
            if await self.districts.get_by_code(updates["code"]) is not None:
                raise ValueError(
                    f"District with code {updates['code']!r} already exists"
                )
        if "name" in updates and updates["name"] != district.name:
            if await self.districts.get_by_name(updates["name"]) is not None:
                raise ValueError(
                    f"District with name {updates['name']!r} already exists"
                )
        return await self.districts.update(district, **updates)

    async def delete_district(self, district_id: uuid.UUID) -> None:
        """Delete a District (cascades to its police stations)."""
        district = await self.get_district(district_id)
        await self.districts.delete(district)


class PoliceStationService:
    """Business logic for PoliceStation."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.stations = PoliceStationRepository(session)
        self.districts = DistrictRepository(session)

    async def create_police_station(
        self, payload: PoliceStationCreate
    ) -> PoliceStation:
        """
        Create a PoliceStation. Verifies the parent district exists and
        rejects a duplicate (name, district_id) pair up front. Syncs the
        new :PoliceStation node to Neo4j once the Postgres write
        succeeds (see `app.neo4j.sync.sync_station`).
        """
        if await self.districts.get_by_pk(id=payload.district_id) is None:
            raise LookupError(f"District {payload.district_id} not found")
        existing = await self.stations.get_by_name_and_district(
            payload.name, payload.district_id
        )
        if existing is not None:
            raise ValueError(
                f"PoliceStation {payload.name!r} already exists in this district"
            )
        station = await self.stations.create(**payload.model_dump(exclude_unset=True))
        sync_station(station)
        return station

    async def get_police_station(self, station_id: uuid.UUID) -> PoliceStation:
        """Fetch a PoliceStation by id, raising if it does not exist."""
        station = await self.stations.get_by_pk(id=station_id)
        if station is None:
            raise LookupError(f"PoliceStation {station_id} not found")
        return station

    async def list_police_stations(
        self, *, limit: int | None = None, offset: int | None = None
    ) -> list[PoliceStation]:
        """List all police stations, with optional pagination."""
        return list(await self.stations.get_all(limit=limit, offset=offset))

    async def list_by_district(self, district_id: uuid.UUID) -> list[PoliceStation]:
        """List all stations belonging to a given district."""
        if await self.districts.get_by_pk(id=district_id) is None:
            raise LookupError(f"District {district_id} not found")
        return await self.stations.get_by_district(district_id)

    async def update_police_station(
        self, station_id: uuid.UUID, payload: PoliceStationUpdate
    ) -> PoliceStation:
        """
        Apply a partial update to a PoliceStation (district is immutable
        here), then re-sync the :PoliceStation node to Neo4j.
        """
        station = await self.get_police_station(station_id)
        updates = payload.model_dump(exclude_unset=True)
        if "name" in updates and updates["name"] != station.name:
            existing = await self.stations.get_by_name_and_district(
                updates["name"], station.district_id
            )
            if existing is not None:
                raise ValueError(
                    f"PoliceStation {updates['name']!r} already exists in this district"
                )
        station = await self.stations.update(station, **updates)
        sync_station(station)
        return station

    async def delete_police_station(self, station_id: uuid.UUID) -> None:
        """Delete a PoliceStation."""
        station = await self.get_police_station(station_id)
        await self.stations.delete(station)


class CrimeCategoryService:
    """Business logic for CrimeCategory."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.categories = CrimeCategoryRepository(session)

    async def create_crime_category(
        self, payload: CrimeCategoryCreate
    ) -> CrimeCategory:
        """
        Create a CrimeCategory, rejecting a duplicate `code` up front.
        Syncs the new :CrimeCategory node to Neo4j once the Postgres
        write succeeds (see `app.neo4j.sync.sync_crime_category`) — this
        node must exist before any FIRCategory's HAS_CATEGORY edge can
        be created (see `app.services.association_service.
        FIRCategoryService`).
        """
        if await self.categories.get_by_code(payload.code) is not None:
            raise ValueError(
                f"CrimeCategory with code {payload.code!r} already exists"
            )
        category = await self.categories.create(**payload.model_dump(exclude_unset=True))
        sync_crime_category(category)
        return category

    async def get_crime_category(self, category_id: uuid.UUID) -> CrimeCategory:
        """Fetch a CrimeCategory by id, raising if it does not exist."""
        category = await self.categories.get_by_pk(id=category_id)
        if category is None:
            raise LookupError(f"CrimeCategory {category_id} not found")
        return category

    async def list_crime_categories(
        self, *, limit: int | None = None, offset: int | None = None
    ) -> list[CrimeCategory]:
        """List all crime categories, with optional pagination."""
        return list(await self.categories.get_all(limit=limit, offset=offset))

    async def list_by_severity(self, severity: str) -> list[CrimeCategory]:
        """List all categories at a given severity tier."""
        return await self.categories.get_by_severity(severity)

    async def update_crime_category(
        self, category_id: uuid.UUID, payload: CrimeCategoryUpdate
    ) -> CrimeCategory:
        """
        Apply a partial update to a CrimeCategory, re-checking `code`
        uniqueness, then re-sync the :CrimeCategory node to Neo4j.
        """
        category = await self.get_crime_category(category_id)
        updates = payload.model_dump(exclude_unset=True)
        if "code" in updates and updates["code"] != category.code:
            if await self.categories.get_by_code(updates["code"]) is not None:
                raise ValueError(
                    f"CrimeCategory with code {updates['code']!r} already exists"
                )
        category = await self.categories.update(category, **updates)
        sync_crime_category(category)
        return category

    async def delete_crime_category(self, category_id: uuid.UUID) -> None:
        """Delete a CrimeCategory."""
        category = await self.get_crime_category(category_id)
        await self.categories.delete(category)