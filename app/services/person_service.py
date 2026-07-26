"""
Services for the Person aggregate: Person, OfficerDetail, CriminalDetail,
VictimDetail.

The three subtype services each enforce the 1:1 relationship with Person
at the business layer: `person.officer_detail` etc. is `uselist=False`
in the ORM (see `app/models/person.py`), so attaching a second
OfficerDetail row to the same person would violate that cardinality —
these services check for an existing subtype row and raise `ValueError`
before ever calling the repository's `create`, rather than letting a
primary-key collision surface as a raw IntegrityError.

Raises only `LookupError` and `ValueError`, per the Phase 10 service
requirements.
"""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.person import CriminalDetail, OfficerDetail, Person, VictimDetail
from app.neo4j.sync import sync_person
from app.repositories.person_repository import (
    CriminalDetailRepository,
    OfficerDetailRepository,
    PersonRepository,
    VictimDetailRepository,
)
from app.repositories.reference_repository import PoliceStationRepository
from app.schemas.person import (
    CriminalDetailCreate,
    CriminalDetailUpdate,
    OfficerDetailCreate,
    OfficerDetailUpdate,
    PersonCreate,
    PersonUpdate,
    VictimDetailCreate,
    VictimDetailUpdate,
)


class PersonService:
    """Business logic for the Person aggregate root."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.persons = PersonRepository(session)

    async def create_person(self, payload: PersonCreate) -> Person:
        """
        Create a Person, rejecting a duplicate national ID up front when
        one is supplied (it's nullable, so many persons may have none).
        Syncs the new :Person node to Neo4j once the Postgres write
        succeeds (see `app.neo4j.sync.sync_person` for failure handling).
        """
        if payload.national_id_number is not None:
            existing = await self.persons.get_by_national_id(
                payload.national_id_number
            )
            if existing is not None:
                raise ValueError(
                    f"Person with national ID {payload.national_id_number!r} "
                    "already exists"
                )
        person = await self.persons.create(**payload.model_dump())
        sync_person(person)
        return person

    async def get_person(self, person_id: uuid.UUID) -> Person:
        """Fetch a Person by id, raising if it does not exist."""
        person = await self.persons.get_by_pk(id=person_id)
        if person is None:
            raise LookupError(f"Person {person_id} not found")
        return person

    async def get_person_with_details(self, person_id: uuid.UUID) -> Person:
        """
        Fetch a Person with all role-subtype records eagerly loaded,
        raising if the person does not exist.
        """
        person = await self.persons.get_with_role_details(person_id)
        if person is None:
            raise LookupError(f"Person {person_id} not found")
        return person

    async def list_persons(
        self, *, limit: int | None = None, offset: int | None = None
    ) -> list[Person]:
        """List all persons, with optional pagination."""
        return list(await self.persons.get_all(limit=limit, offset=offset))

    async def search_by_name(self, name_fragment: str) -> list[Person]:
        """Case-insensitive partial match on full_name."""
        return await self.persons.search_by_name(name_fragment)

    async def update_person(
        self, person_id: uuid.UUID, payload: PersonUpdate
    ) -> Person:
        """
        Apply a partial update to a Person, then re-sync the :Person
        node to Neo4j so its properties stay current.
        """
        person = await self.get_person(person_id)
        updates = payload.model_dump(exclude_unset=True)
        if (
            "national_id_number" in updates
            and updates["national_id_number"] is not None
            and updates["national_id_number"] != person.national_id_number
        ):
            existing = await self.persons.get_by_national_id(
                updates["national_id_number"]
            )
            if existing is not None:
                raise ValueError(
                    f"Person with national ID {updates['national_id_number']!r} "
                    "already exists"
                )
        person = await self.persons.update(person, **updates)
        sync_person(person)
        return person

    async def delete_person(self, person_id: uuid.UUID) -> None:
        """
        Delete a Person. Cascades to officer/criminal/victim detail rows
        (see Person model's `cascade="all, delete-orphan"`).
        """
        person = await self.get_person(person_id)
        await self.persons.delete(person)


class OfficerDetailService:
    """Business logic for OfficerDetail."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.officer_details = OfficerDetailRepository(session)
        self.persons = PersonRepository(session)
        self.stations = PoliceStationRepository(session)

    async def create_officer_detail(
        self, person_id: uuid.UUID, payload: OfficerDetailCreate
    ) -> OfficerDetail:
        """
        Attach an OfficerDetail to a Person. Verifies the Person and the
        target PoliceStation both exist, that the Person does not
        already have an OfficerDetail (1:1), and that the badge number
        is not already in use.
        """
        if await self.persons.get_by_pk(id=person_id) is None:
            raise LookupError(f"Person {person_id} not found")
        if await self.officer_details.get_by_pk(person_id=person_id) is not None:
            raise ValueError(f"Person {person_id} already has an OfficerDetail")
        if await self.stations.get_by_pk(id=payload.station_id) is None:
            raise LookupError(f"PoliceStation {payload.station_id} not found")
        if await self.officer_details.get_by_badge_number(payload.badge_number):
            raise ValueError(
                f"Badge number {payload.badge_number!r} is already in use"
            )
        return await self.officer_details.create(
            person_id=person_id, **payload.model_dump()
        )

    async def get_officer_detail(self, person_id: uuid.UUID) -> OfficerDetail:
        """Fetch an OfficerDetail by its person_id, raising if absent."""
        officer = await self.officer_details.get_by_pk(person_id=person_id)
        if officer is None:
            raise LookupError(f"OfficerDetail for person {person_id} not found")
        return officer

    async def get_by_badge_number(self, badge_number: str) -> OfficerDetail:
        """Fetch an OfficerDetail by its unique badge number."""
        officer = await self.officer_details.get_by_badge_number(badge_number)
        if officer is None:
            raise LookupError(f"OfficerDetail with badge {badge_number!r} not found")
        return officer

    async def list_by_station(self, station_id: uuid.UUID) -> list[OfficerDetail]:
        """List officers posted to a given station."""
        if await self.stations.get_by_pk(id=station_id) is None:
            raise LookupError(f"PoliceStation {station_id} not found")
        return await self.officer_details.get_by_station(station_id)

    async def update_officer_detail(
        self, person_id: uuid.UUID, payload: OfficerDetailUpdate
    ) -> OfficerDetail:
        """Apply a partial update to an OfficerDetail."""
        officer = await self.get_officer_detail(person_id)
        updates = payload.model_dump(exclude_unset=True)
        if "station_id" in updates:
            if await self.stations.get_by_pk(id=updates["station_id"]) is None:
                raise LookupError(f"PoliceStation {updates['station_id']} not found")
        if (
            "badge_number" in updates
            and updates["badge_number"] != officer.badge_number
        ):
            existing = await self.officer_details.get_by_badge_number(
                updates["badge_number"]
            )
            if existing is not None:
                raise ValueError(
                    f"Badge number {updates['badge_number']!r} is already in use"
                )
        return await self.officer_details.update(officer, **updates)

    async def delete_officer_detail(self, person_id: uuid.UUID) -> None:
        """Remove the OfficerDetail role from a Person."""
        officer = await self.get_officer_detail(person_id)
        await self.officer_details.delete(officer)


class CriminalDetailService:
    """Business logic for CriminalDetail."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.criminal_details = CriminalDetailRepository(session)
        self.persons = PersonRepository(session)

    async def create_criminal_detail(
        self, person_id: uuid.UUID, payload: CriminalDetailCreate
    ) -> CriminalDetail:
        """
        Attach a CriminalDetail to a Person. Verifies the Person exists
        and does not already have a CriminalDetail (1:1).
        """
        if await self.persons.get_by_pk(id=person_id) is None:
            raise LookupError(f"Person {person_id} not found")
        if await self.criminal_details.get_by_pk(person_id=person_id) is not None:
            raise ValueError(f"Person {person_id} already has a CriminalDetail")
        return await self.criminal_details.create(
            person_id=person_id, **payload.model_dump()
        )

    async def get_criminal_detail(self, person_id: uuid.UUID) -> CriminalDetail:
        """Fetch a CriminalDetail by its person_id, raising if absent."""
        criminal = await self.criminal_details.get_by_pk(person_id=person_id)
        if criminal is None:
            raise LookupError(f"CriminalDetail for person {person_id} not found")
        return criminal

    async def list_by_risk_level(self, risk_level: str) -> list[CriminalDetail]:
        """List criminal-detail records at a given risk tier."""
        return await self.criminal_details.get_by_risk_level(risk_level)

    async def update_criminal_detail(
        self, person_id: uuid.UUID, payload: CriminalDetailUpdate
    ) -> CriminalDetail:
        """Apply a partial update to a CriminalDetail."""
        criminal = await self.get_criminal_detail(person_id)
        updates = payload.model_dump(exclude_unset=True)
        return await self.criminal_details.update(criminal, **updates)

    async def delete_criminal_detail(self, person_id: uuid.UUID) -> None:
        """Remove the CriminalDetail role from a Person."""
        criminal = await self.get_criminal_detail(person_id)
        await self.criminal_details.delete(criminal)


class VictimDetailService:
    """Business logic for VictimDetail."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.victim_details = VictimDetailRepository(session)
        self.persons = PersonRepository(session)

    async def create_victim_detail(
        self, person_id: uuid.UUID, payload: VictimDetailCreate
    ) -> VictimDetail:
        """
        Attach a VictimDetail to a Person. Verifies the Person exists
        and does not already have a VictimDetail (1:1).
        """
        if await self.persons.get_by_pk(id=person_id) is None:
            raise LookupError(f"Person {person_id} not found")
        if await self.victim_details.get_by_pk(person_id=person_id) is not None:
            raise ValueError(f"Person {person_id} already has a VictimDetail")
        return await self.victim_details.create(
            person_id=person_id, **payload.model_dump()
        )

    async def get_victim_detail(self, person_id: uuid.UUID) -> VictimDetail:
        """Fetch a VictimDetail by its person_id, raising if absent."""
        victim = await self.victim_details.get_by_pk(person_id=person_id)
        if victim is None:
            raise LookupError(f"VictimDetail for person {person_id} not found")
        return victim

    async def list_vulnerable(self) -> list[VictimDetail]:
        """List victim-detail records flagged as vulnerable."""
        return await self.victim_details.get_vulnerable()

    async def update_victim_detail(
        self, person_id: uuid.UUID, payload: VictimDetailUpdate
    ) -> VictimDetail:
        """Apply a partial update to a VictimDetail."""
        victim = await self.get_victim_detail(person_id)
        updates = payload.model_dump(exclude_unset=True)
        return await self.victim_details.update(victim, **updates)

    async def delete_victim_detail(self, person_id: uuid.UUID) -> None:
        """Remove the VictimDetail role from a Person."""
        victim = await self.get_victim_detail(person_id)
        await self.victim_details.delete(victim)