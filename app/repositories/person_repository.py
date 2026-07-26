"""
Repositories for the Person aggregate: Person, OfficerDetail,
CriminalDetail, VictimDetail.

The three subtype models share their primary key with `person.person_id`
(exposed as the Python attribute `person_id` on each subtype, per
`app/models/person.py`) rather than using UUIDMixin's `id`.
`BaseRepository.get_by_pk` already resolves this generically via the
mapper, so `PersonRepository.get_by_pk(id=...)` and, say,
`OfficerDetailRepository.get_by_pk(person_id=...)` both work without any
override here.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.person import CriminalDetail, OfficerDetail, Person, VictimDetail
from app.repositories.base import BaseRepository


class PersonRepository(BaseRepository[Person]):
    """Repository for the Person aggregate root."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Person)

    async def get_by_national_id(self, national_id_number: str) -> Person | None:
        """Look up a person by their unique national ID number."""
        stmt = select(Person).where(Person.national_id_number == national_id_number)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_with_role_details(self, person_id: uuid.UUID) -> Person | None:
        """
        Fetch a person with all three role-subtype relationships eagerly
        loaded, for endpoints that render a person's full profile in one
        response instead of triggering three lazy-load round trips.
        """
        stmt = (
            select(Person)
            .where(Person.id == person_id)
            .options(
                selectinload(Person.officer_detail),
                selectinload(Person.criminal_detail),
                selectinload(Person.victim_detail),
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def search_by_name(self, name_fragment: str) -> list[Person]:
        """Case-insensitive partial match on full_name, for search boxes."""
        stmt = select(Person).where(Person.full_name.ilike(f"%{name_fragment}%"))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class OfficerDetailRepository(BaseRepository[OfficerDetail]):
    """
    Repository for OfficerDetail. Primary key attribute is `person_id`
    (shared with `person.person_id`), which `BaseRepository` resolves
    generically — no override needed for get_by_pk/exists.
    """

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, OfficerDetail)

    async def get_by_badge_number(self, badge_number: str) -> OfficerDetail | None:
        """Look up an officer by their unique badge number."""
        stmt = select(OfficerDetail).where(OfficerDetail.badge_number == badge_number)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_station(self, station_id: uuid.UUID) -> list[OfficerDetail]:
        """All officers currently posted to a given station."""
        stmt = select(OfficerDetail).where(OfficerDetail.station_id == station_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class CriminalDetailRepository(BaseRepository[CriminalDetail]):
    """Repository for CriminalDetail (primary key attribute `person_id`)."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, CriminalDetail)

    async def get_by_risk_level(self, risk_level: str) -> list[CriminalDetail]:
        """All criminal-detail records at a given risk tier."""
        stmt = select(CriminalDetail).where(CriminalDetail.risk_level == risk_level)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class VictimDetailRepository(BaseRepository[VictimDetail]):
    """Repository for VictimDetail (primary key attribute `person_id`)."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, VictimDetail)

    async def get_vulnerable(self) -> list[VictimDetail]:
        """All victim-detail records flagged as vulnerable."""
        stmt = select(VictimDetail).where(VictimDetail.vulnerability_flag.is_(True))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
