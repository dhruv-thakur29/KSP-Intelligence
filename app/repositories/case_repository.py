"""
Repositories for the case-management models: CrimeRecord,
CrimeTimelineEvent, Evidence.

CrimeRecord's primary key attribute is `id`, mapped to the `case_id`
column via UUIDMixin's `__pk_name__` override; CrimeTimelineEvent's is
mapped to `event_id` the same way. `BaseRepository` resolves both
generically, so `CrimeRecordRepository.get_by_pk(id=...)` works exactly
like it would for any other UUIDMixin model.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.case import CrimeRecord, CrimeTimelineEvent, Evidence
from app.repositories.base import BaseRepository


class CrimeRecordRepository(BaseRepository[CrimeRecord]):
    """Repository for CrimeRecord (the operational investigation case)."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, CrimeRecord)

    async def get_by_fir(self, fir_id: uuid.UUID) -> CrimeRecord | None:
        """
        Look up the CrimeRecord opened against a given FIR — at most one,
        enforced by the unique constraint on `crime_record.fir_id`.
        """
        stmt = select(CrimeRecord).where(CrimeRecord.fir_id == fir_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_district(self, district_id: uuid.UUID) -> list[CrimeRecord]:
        """All cases attributed to a given district (denormalized field)."""
        stmt = select(CrimeRecord).where(CrimeRecord.district_id == district_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_status(self, status: str) -> list[CrimeRecord]:
        """All cases currently in a given lifecycle status."""
        stmt = select(CrimeRecord).where(CrimeRecord.status == status)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_with_details(self, case_id: uuid.UUID) -> CrimeRecord | None:
        """
        Fetch a case with its FIR, timeline events, and evidence items
        eagerly loaded, for the full case-detail view.
        """
        stmt = (
            select(CrimeRecord)
            .where(CrimeRecord.id == case_id)
            .options(
                selectinload(CrimeRecord.fir),
                selectinload(CrimeRecord.timeline_events),
                selectinload(CrimeRecord.evidence_items),
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()


class CrimeTimelineEventRepository(BaseRepository[CrimeTimelineEvent]):
    """Repository for CrimeTimelineEvent."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, CrimeTimelineEvent)

    async def get_by_case(self, case_id: uuid.UUID) -> list[CrimeTimelineEvent]:
        """
        A case's full timeline, oldest first — the natural reading order
        for a case-history view.
        """
        stmt = (
            select(CrimeTimelineEvent)
            .where(CrimeTimelineEvent.case_id == case_id)
            .order_by(CrimeTimelineEvent.event_date)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_event_type(self, event_type: str) -> list[CrimeTimelineEvent]:
        """All timeline events of a given type, across cases."""
        stmt = select(CrimeTimelineEvent).where(
            CrimeTimelineEvent.event_type == event_type
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class EvidenceRepository(BaseRepository[Evidence]):
    """Repository for Evidence."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Evidence)

    async def get_by_case(self, case_id: uuid.UUID) -> list[Evidence]:
        """All evidence items collected for a given case."""
        stmt = select(Evidence).where(Evidence.case_id == case_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_collecting_officer(
        self, officer_person_id: uuid.UUID
    ) -> list[Evidence]:
        """All evidence items collected by a given officer, across cases."""
        stmt = select(Evidence).where(
            Evidence.collected_by_officer_id == officer_person_id
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
