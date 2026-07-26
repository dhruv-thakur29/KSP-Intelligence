"""
Repository for the FIR model.

FIR is a plain UUIDMixin model (scalar `id` primary key, mapped to the
`fir_id` column), so generic CRUD from `BaseRepository` covers create/
read/update/delete. The methods here are the lookups FIR-specific
workflows actually need: resolving by the statutory `fir_number`,
listing by station, and eager-loading the 1:1 `CrimeRecord` so an
investigation's parent FIR and its case can be rendered together.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.fir import FIR
from app.repositories.base import BaseRepository


class FIRRepository(BaseRepository[FIR]):
    """Repository for FIR."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, FIR)

    async def get_by_fir_number(self, fir_number: str) -> FIR | None:
        """Look up an FIR by its unique statutory FIR number."""
        stmt = select(FIR).where(FIR.fir_number == fir_number)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_station(self, station_id: uuid.UUID) -> list[FIR]:
        """All FIRs registered at a given police station."""
        stmt = select(FIR).where(FIR.station_id == station_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_filing_officer(self, officer_person_id: uuid.UUID) -> list[FIR]:
        """All FIRs filed by a given officer."""
        stmt = select(FIR).where(FIR.filed_by_officer_id == officer_person_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_with_case(self, fir_id: uuid.UUID) -> FIR | None:
        """
        Fetch an FIR with its 1:1 CrimeRecord eagerly loaded, for
        endpoints that need to show the FIR alongside the investigation
        it opened without a second lazy-load round trip.
        """
        stmt = (
            select(FIR).where(FIR.id == fir_id).options(selectinload(FIR.case))
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_without_case(self) -> list[FIR]:
        """
        FIRs that have not yet had a CrimeRecord opened against them —
        the intake queue for investigators picking up new complaints.
        """
        stmt = select(FIR).where(~FIR.case.has())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
