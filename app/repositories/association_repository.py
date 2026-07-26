"""
Repositories for the association models: FIRAccused, FIRVictim,
FIRCategory, InvestigationAssignment.

FIRAccused, FIRVictim, and FIRCategory each use a composite primary key
(two FK columns, no surrogate). `BaseRepository.get_by_pk` /
`.exists()` already handle this generically — e.g.
`FIRAccusedRepository.get_by_pk(fir_id=..., person_id=...)` — since the
mapper reports both columns as the primary key and their attribute names
already match their column names for these models.

InvestigationAssignment instead uses a UUIDMixin surrogate key (`id`,
mapped to `assignment_id`), specifically so an officer can be assigned,
relieved, and reassigned to the same case without a composite-PK
collision — see the model docstring in `app/models/associations.py`.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.associations import (
    FIRAccused,
    FIRCategory,
    FIRVictim,
    InvestigationAssignment,
)
from app.repositories.base import BaseRepository


class FIRAccusedRepository(BaseRepository[FIRAccused]):
    """Repository for FIRAccused (composite PK: fir_id, person_id)."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, FIRAccused)

    async def get_by_fir(self, fir_id: uuid.UUID) -> list[FIRAccused]:
        """All persons named as accused on a given FIR."""
        stmt = select(FIRAccused).where(FIRAccused.fir_id == fir_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_person(self, person_id: uuid.UUID) -> list[FIRAccused]:
        """Every FIR a given person has been named as accused on."""
        stmt = select(FIRAccused).where(FIRAccused.person_id == person_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class FIRVictimRepository(BaseRepository[FIRVictim]):
    """Repository for FIRVictim (composite PK: fir_id, person_id)."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, FIRVictim)

    async def get_by_fir(self, fir_id: uuid.UUID) -> list[FIRVictim]:
        """All persons named as victims on a given FIR."""
        stmt = select(FIRVictim).where(FIRVictim.fir_id == fir_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_complainant(self, fir_id: uuid.UUID) -> FIRVictim | None:
        """
        The single victim row flagged as the complainant for a given
        FIR, if one has been recorded yet.
        """
        stmt = select(FIRVictim).where(
            FIRVictim.fir_id == fir_id, FIRVictim.is_complainant.is_(True)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_person(self, person_id: uuid.UUID) -> list[FIRVictim]:
        """Every FIR a given person has been named as victim on."""
        stmt = select(FIRVictim).where(FIRVictim.person_id == person_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class FIRCategoryRepository(BaseRepository[FIRCategory]):
    """Repository for FIRCategory (composite PK: fir_id, category_id)."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, FIRCategory)

    async def get_by_fir(self, fir_id: uuid.UUID) -> list[FIRCategory]:
        """All offence categories an FIR is filed under."""
        stmt = select(FIRCategory).where(FIRCategory.fir_id == fir_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_primary_category(self, fir_id: uuid.UUID) -> FIRCategory | None:
        """
        The single category row flagged as primary for a given FIR, if
        one has been designated yet.
        """
        stmt = select(FIRCategory).where(
            FIRCategory.fir_id == fir_id, FIRCategory.is_primary_category.is_(True)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_category(self, category_id: uuid.UUID) -> list[FIRCategory]:
        """Every FIR filed under a given offence category."""
        stmt = select(FIRCategory).where(FIRCategory.category_id == category_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class InvestigationAssignmentRepository(BaseRepository[InvestigationAssignment]):
    """
    Repository for InvestigationAssignment. Primary key attribute is
    `id` (mapped to `assignment_id`), resolved generically by
    `BaseRepository` like any other UUIDMixin model.
    """

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, InvestigationAssignment)

    async def get_by_case(self, case_id: uuid.UUID) -> list[InvestigationAssignment]:
        """Every assignment ever made against a given case, including
        past (relieved) ones — callers filter on `relieved_date` if only
        the active roster is needed."""
        stmt = select(InvestigationAssignment).where(
            InvestigationAssignment.case_id == case_id
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_active_by_case(
        self, case_id: uuid.UUID
    ) -> list[InvestigationAssignment]:
        """Currently active (not yet relieved) assignments for a case."""
        stmt = select(InvestigationAssignment).where(
            InvestigationAssignment.case_id == case_id,
            InvestigationAssignment.relieved_date.is_(None),
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_officer(
        self, officer_person_id: uuid.UUID
    ) -> list[InvestigationAssignment]:
        """Every assignment ever made to a given officer, across cases."""
        stmt = select(InvestigationAssignment).where(
            InvestigationAssignment.officer_person_id == officer_person_id
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
