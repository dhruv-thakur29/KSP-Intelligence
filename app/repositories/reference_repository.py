"""
Repositories for the reference/lookup models: District, PoliceStation,
CrimeCategory.

All three are plain UUIDMixin models with a scalar `id` primary key, so
generic CRUD from `BaseRepository` covers most access. The lookup
methods added here (`get_by_code`, `get_by_name_and_district`, ...) exist
because "look this reference row up by its natural key" is a query every
higher layer needs (e.g. resolving a district by code from an import
file) and shouldn't be reimplemented ad hoc wherever it's needed.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.reference import CrimeCategory, District, PoliceStation
from app.repositories.base import BaseRepository


class DistrictRepository(BaseRepository[District]):
    """Repository for District, keyed by its unique `code` / `name`."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, District)

    async def get_by_code(self, code: str) -> District | None:
        """Look up a district by its unique short code."""
        stmt = select(District).where(District.code == code)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_name(self, name: str) -> District | None:
        """Look up a district by its unique name."""
        stmt = select(District).where(District.name == name)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()


class PoliceStationRepository(BaseRepository[PoliceStation]):
    """
    Repository for PoliceStation. Primary key attribute is `id` (mapped
    to the `station_id` column via UUIDMixin's `__pk_name__` override),
    which `BaseRepository` already resolves generically.
    """

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, PoliceStation)

    async def get_by_district(self, district_id: uuid.UUID) -> list[PoliceStation]:
        """All stations belonging to a given district."""
        stmt = select(PoliceStation).where(PoliceStation.district_id == district_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_name_and_district(
        self, name: str, district_id: uuid.UUID
    ) -> PoliceStation | None:
        """
        Look up a station by its (name, district_id) unique constraint —
        the natural key enforced at the DB level by `name_district_id`.
        """
        stmt = select(PoliceStation).where(
            PoliceStation.name == name, PoliceStation.district_id == district_id
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()


class CrimeCategoryRepository(BaseRepository[CrimeCategory]):
    """Repository for CrimeCategory, keyed by its unique `code`."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, CrimeCategory)

    async def get_by_code(self, code: str) -> CrimeCategory | None:
        """Look up a crime category by its unique offence-section code."""
        stmt = select(CrimeCategory).where(CrimeCategory.code == code)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_severity(self, severity: str) -> list[CrimeCategory]:
        """All categories at a given severity tier."""
        stmt = select(CrimeCategory).where(CrimeCategory.severity == severity)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
