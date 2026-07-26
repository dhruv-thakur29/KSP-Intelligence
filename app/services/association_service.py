"""
Services for the association models: FIRAccused, FIRVictim, FIRCategory,
InvestigationAssignment.

Houses the two remaining flagship business rules from the Phase 10
requirements:

- `FIRVictimService.add_victim` enforces that only one FIRVictim row
  per FIR may have `is_complainant=True`.
- `FIRCategoryService.add_category` enforces that only one FIRCategory
  row per FIR may have `is_primary_category=True`.

Raises only `LookupError` and `ValueError`, per the Phase 10 service
requirements.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.associations import (
    FIRAccused,
    FIRCategory,
    FIRVictim,
    InvestigationAssignment,
)
from app.neo4j.sync import (
    sync_accused,
    sync_fir_category,
    sync_investigation_assignment,
    sync_victim,
)
from app.repositories.association_repository import (
    FIRAccusedRepository,
    FIRCategoryRepository,
    FIRVictimRepository,
    InvestigationAssignmentRepository,
)
from app.repositories.case_repository import CrimeRecordRepository
from app.repositories.fir_repository import FIRRepository
from app.repositories.person_repository import OfficerDetailRepository, PersonRepository
from app.repositories.reference_repository import CrimeCategoryRepository
from app.schemas.associations import (
    FIRAccusedCreate,
    FIRAccusedUpdate,
    FIRCategoryCreate,
    FIRCategoryUpdate,
    FIRVictimCreate,
    FIRVictimUpdate,
    InvestigationAssignmentCreate,
    InvestigationAssignmentUpdate,
)


class FIRAccusedService:
    """Business logic for FIRAccused."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.fir_accused = FIRAccusedRepository(session)
        self.firs = FIRRepository(session)
        self.persons = PersonRepository(session)

    async def add_accused(self, payload: FIRAccusedCreate) -> FIRAccused:
        """
        Name a Person as accused on an FIR. Verifies the FIR and Person
        both exist, and rejects naming the same person twice on the
        same FIR (the composite primary key would reject it anyway, but
        checking here raises a clear ValueError instead of an
        IntegrityError). Syncs the (Person)-[:ACCUSED_IN]->(FIR) edge to
        Neo4j once the Postgres write succeeds (see
        `app.neo4j.sync.sync_accused`).
        """
        if await self.firs.get_by_pk(id=payload.fir_id) is None:
            raise LookupError(f"FIR {payload.fir_id} not found")
        if await self.persons.get_by_pk(id=payload.person_id) is None:
            raise LookupError(f"Person {payload.person_id} not found")
        if await self.fir_accused.exists(
            fir_id=payload.fir_id, person_id=payload.person_id
        ):
            raise ValueError(
                f"Person {payload.person_id} is already named as accused on "
                f"FIR {payload.fir_id}"
            )
        row = await self.fir_accused.create(**payload.model_dump())
        sync_accused(row)
        return row

    async def get_accused(self, fir_id: uuid.UUID, person_id: uuid.UUID) -> FIRAccused:
        """Fetch a single FIRAccused row by its composite key."""
        row = await self.fir_accused.get_by_pk(fir_id=fir_id, person_id=person_id)
        if row is None:
            raise LookupError(
                f"FIRAccused for FIR {fir_id} / person {person_id} not found"
            )
        return row

    async def list_by_fir(self, fir_id: uuid.UUID) -> list[FIRAccused]:
        """All persons named as accused on a given FIR."""
        if await self.firs.get_by_pk(id=fir_id) is None:
            raise LookupError(f"FIR {fir_id} not found")
        return await self.fir_accused.get_by_fir(fir_id)

    async def list_by_person(self, person_id: uuid.UUID) -> list[FIRAccused]:
        """Every FIR a given person has been named as accused on."""
        if await self.persons.get_by_pk(id=person_id) is None:
            raise LookupError(f"Person {person_id} not found")
        return await self.fir_accused.get_by_person(person_id)

    async def update_accused(
        self, fir_id: uuid.UUID, person_id: uuid.UUID, payload: FIRAccusedUpdate
    ) -> FIRAccused:
        """
        Apply a partial update (arrest_status/remarks) to an FIRAccused
        row, then re-sync its ACCUSED_IN edge to Neo4j.
        """
        row = await self.get_accused(fir_id, person_id)
        updates = payload.model_dump(exclude_unset=True)
        row = await self.fir_accused.update(row, **updates)
        sync_accused(row)
        return row

    async def remove_accused(self, fir_id: uuid.UUID, person_id: uuid.UUID) -> None:
        """Remove a person's accused association with an FIR."""
        row = await self.get_accused(fir_id, person_id)
        await self.fir_accused.delete(row)


class FIRVictimService:
    """Business logic for FIRVictim."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.fir_victims = FIRVictimRepository(session)
        self.firs = FIRRepository(session)
        self.persons = PersonRepository(session)

    async def add_victim(self, payload: FIRVictimCreate) -> FIRVictim:
        """
        Name a Person as victim on an FIR. Verifies the FIR and Person
        both exist, rejects naming the same person twice on the same
        FIR, and — the flagship rule — rejects `is_complainant=True`
        when the FIR already has a different complainant. Syncs the
        (Person)-[:VICTIM_OF]->(FIR) edge to Neo4j once the Postgres
        write succeeds (see `app.neo4j.sync.sync_victim`).
        """
        if await self.firs.get_by_pk(id=payload.fir_id) is None:
            raise LookupError(f"FIR {payload.fir_id} not found")
        if await self.persons.get_by_pk(id=payload.person_id) is None:
            raise LookupError(f"Person {payload.person_id} not found")
        if await self.fir_victims.exists(
            fir_id=payload.fir_id, person_id=payload.person_id
        ):
            raise ValueError(
                f"Person {payload.person_id} is already named as victim on "
                f"FIR {payload.fir_id}"
            )
        if payload.is_complainant:
            existing_complainant = await self.fir_victims.get_complainant(
                payload.fir_id
            )
            if existing_complainant is not None:
                raise ValueError(
                    f"FIR {payload.fir_id} already has a complainant "
                    f"(person {existing_complainant.person_id})"
                )
        row = await self.fir_victims.create(**payload.model_dump())
        sync_victim(row)
        return row

    async def get_victim(self, fir_id: uuid.UUID, person_id: uuid.UUID) -> FIRVictim:
        """Fetch a single FIRVictim row by its composite key."""
        row = await self.fir_victims.get_by_pk(fir_id=fir_id, person_id=person_id)
        if row is None:
            raise LookupError(
                f"FIRVictim for FIR {fir_id} / person {person_id} not found"
            )
        return row

    async def list_by_fir(self, fir_id: uuid.UUID) -> list[FIRVictim]:
        """All persons named as victims on a given FIR."""
        if await self.firs.get_by_pk(id=fir_id) is None:
            raise LookupError(f"FIR {fir_id} not found")
        return await self.fir_victims.get_by_fir(fir_id)

    async def get_complainant(self, fir_id: uuid.UUID) -> FIRVictim:
        """The FIRVictim row flagged as complainant for a given FIR."""
        if await self.firs.get_by_pk(id=fir_id) is None:
            raise LookupError(f"FIR {fir_id} not found")
        row = await self.fir_victims.get_complainant(fir_id)
        if row is None:
            raise LookupError(f"FIR {fir_id} has no complainant recorded")
        return row

    async def list_by_person(self, person_id: uuid.UUID) -> list[FIRVictim]:
        """Every FIR a given person has been named as victim on."""
        if await self.persons.get_by_pk(id=person_id) is None:
            raise LookupError(f"Person {person_id} not found")
        return await self.fir_victims.get_by_person(person_id)

    async def update_victim(
        self, fir_id: uuid.UUID, person_id: uuid.UUID, payload: FIRVictimUpdate
    ) -> FIRVictim:
        """
        Apply a partial update to an FIRVictim row. Setting
        `is_complainant=True` here is checked against the same
        one-complainant-per-FIR rule as `add_victim`. Re-syncs its
        VICTIM_OF edge to Neo4j afterward.
        """
        row = await self.get_victim(fir_id, person_id)
        updates = payload.model_dump(exclude_unset=True)
        if updates.get("is_complainant") is True and not row.is_complainant:
            existing_complainant = await self.fir_victims.get_complainant(fir_id)
            if (
                existing_complainant is not None
                and existing_complainant.person_id != person_id
            ):
                raise ValueError(
                    f"FIR {fir_id} already has a complainant "
                    f"(person {existing_complainant.person_id})"
                )
        row = await self.fir_victims.update(row, **updates)
        sync_victim(row)
        return row

    async def remove_victim(self, fir_id: uuid.UUID, person_id: uuid.UUID) -> None:
        """Remove a person's victim association with an FIR."""
        row = await self.get_victim(fir_id, person_id)
        await self.fir_victims.delete(row)


class FIRCategoryService:
    """Business logic for FIRCategory."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.fir_categories = FIRCategoryRepository(session)
        self.firs = FIRRepository(session)
        self.categories = CrimeCategoryRepository(session)
        self.cases = CrimeRecordRepository(session)

    async def add_category(self, payload: FIRCategoryCreate) -> FIRCategory:
        """
        File an FIR under an offence category. Verifies the FIR and
        CrimeCategory both exist, rejects filing the same category
        twice on the same FIR, and — the flagship rule — rejects
        `is_primary_category=True` when the FIR already has a different
        primary category. Syncs the (Case)-[:HAS_CATEGORY]->
        (CrimeCategory) edge to Neo4j once the Postgres write succeeds,
        resolving the FIR's CrimeRecord (if one exists yet) since the
        edge is Case -> CrimeCategory, not FIR -> CrimeCategory — see
        `app.neo4j.sync.sync_fir_category`.
        """
        if await self.firs.get_by_pk(id=payload.fir_id) is None:
            raise LookupError(f"FIR {payload.fir_id} not found")
        if await self.categories.get_by_pk(id=payload.category_id) is None:
            raise LookupError(f"CrimeCategory {payload.category_id} not found")
        if await self.fir_categories.exists(
            fir_id=payload.fir_id, category_id=payload.category_id
        ):
            raise ValueError(
                f"FIR {payload.fir_id} is already filed under category "
                f"{payload.category_id}"
            )
        if payload.is_primary_category:
            existing_primary = await self.fir_categories.get_primary_category(
                payload.fir_id
            )
            if existing_primary is not None:
                raise ValueError(
                    f"FIR {payload.fir_id} already has a primary category "
                    f"({existing_primary.category_id})"
                )
        row = await self.fir_categories.create(**payload.model_dump())
        case = await self.cases.get_by_fir(payload.fir_id)
        sync_fir_category(row, case_id=str(case.id) if case is not None else None)
        return row

    async def get_category_link(
        self, fir_id: uuid.UUID, category_id: uuid.UUID
    ) -> FIRCategory:
        """Fetch a single FIRCategory row by its composite key."""
        row = await self.fir_categories.get_by_pk(
            fir_id=fir_id, category_id=category_id
        )
        if row is None:
            raise LookupError(
                f"FIRCategory for FIR {fir_id} / category {category_id} not found"
            )
        return row

    async def list_by_fir(self, fir_id: uuid.UUID) -> list[FIRCategory]:
        """All offence categories an FIR is filed under."""
        if await self.firs.get_by_pk(id=fir_id) is None:
            raise LookupError(f"FIR {fir_id} not found")
        return await self.fir_categories.get_by_fir(fir_id)

    async def get_primary_category(self, fir_id: uuid.UUID) -> FIRCategory:
        """The FIRCategory row flagged as primary for a given FIR."""
        if await self.firs.get_by_pk(id=fir_id) is None:
            raise LookupError(f"FIR {fir_id} not found")
        row = await self.fir_categories.get_primary_category(fir_id)
        if row is None:
            raise LookupError(f"FIR {fir_id} has no primary category recorded")
        return row

    async def list_by_category(self, category_id: uuid.UUID) -> list[FIRCategory]:
        """Every FIR filed under a given offence category."""
        if await self.categories.get_by_pk(id=category_id) is None:
            raise LookupError(f"CrimeCategory {category_id} not found")
        return await self.fir_categories.get_by_category(category_id)

    async def update_category_link(
        self, fir_id: uuid.UUID, category_id: uuid.UUID, payload: FIRCategoryUpdate
    ) -> FIRCategory:
        """
        Apply a partial update to an FIRCategory row. Setting
        `is_primary_category=True` here is checked against the same
        one-primary-category-per-FIR rule as `add_category`. Re-syncs
        its HAS_CATEGORY edge to Neo4j afterward.
        """
        row = await self.get_category_link(fir_id, category_id)
        updates = payload.model_dump(exclude_unset=True)
        if updates.get("is_primary_category") is True and not row.is_primary_category:
            existing_primary = await self.fir_categories.get_primary_category(fir_id)
            if (
                existing_primary is not None
                and existing_primary.category_id != category_id
            ):
                raise ValueError(
                    f"FIR {fir_id} already has a primary category "
                    f"({existing_primary.category_id})"
                )
        row = await self.fir_categories.update(row, **updates)
        case = await self.cases.get_by_fir(fir_id)
        sync_fir_category(row, case_id=str(case.id) if case is not None else None)
        return row

    async def remove_category(
        self, fir_id: uuid.UUID, category_id: uuid.UUID
    ) -> None:
        """Remove an offence category from an FIR."""
        row = await self.get_category_link(fir_id, category_id)
        await self.fir_categories.delete(row)


class InvestigationAssignmentService:
    """Business logic for InvestigationAssignment."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.assignments = InvestigationAssignmentRepository(session)
        self.cases = CrimeRecordRepository(session)
        self.officer_details = OfficerDetailRepository(session)

    async def assign_officer(
        self, payload: InvestigationAssignmentCreate
    ) -> InvestigationAssignment:
        """
        Assign an officer to a case. Verifies the case and officer both
        exist, and rejects a duplicate *active* assignment (same case +
        officer, not yet relieved) — a relieved-and-reassigned pair is
        fine (that's exactly what the surrogate key exists for; see
        `app/models/associations.py`), a doubled-up active one is not.
        Syncs the (OfficerDetail person)-[:INVESTIGATES]->(Case) edge to
        Neo4j once the Postgres write succeeds (see
        `app.neo4j.sync.sync_investigation_assignment`).
        """
        if await self.cases.get_by_pk(id=payload.case_id) is None:
            raise LookupError(f"CrimeRecord {payload.case_id} not found")
        if (
            await self.officer_details.get_by_pk(person_id=payload.officer_person_id)
            is None
        ):
            raise LookupError(f"OfficerDetail {payload.officer_person_id} not found")
        active = await self.assignments.get_active_by_case(payload.case_id)
        if any(a.officer_person_id == payload.officer_person_id for a in active):
            raise ValueError(
                f"Officer {payload.officer_person_id} already has an active "
                f"assignment on case {payload.case_id}"
            )
        assignment = await self.assignments.create(**payload.model_dump(exclude_unset=True))
        sync_investigation_assignment(assignment)
        return assignment

    async def get_assignment(
        self, assignment_id: uuid.UUID
    ) -> InvestigationAssignment:
        """Fetch an InvestigationAssignment by id, raising if absent."""
        assignment = await self.assignments.get_by_pk(id=assignment_id)
        if assignment is None:
            raise LookupError(f"InvestigationAssignment {assignment_id} not found")
        return assignment

    async def list_by_case(
        self, case_id: uuid.UUID
    ) -> list[InvestigationAssignment]:
        """Every assignment ever made against a case, past and present."""
        if await self.cases.get_by_pk(id=case_id) is None:
            raise LookupError(f"CrimeRecord {case_id} not found")
        return await self.assignments.get_by_case(case_id)

    async def list_active_by_case(
        self, case_id: uuid.UUID
    ) -> list[InvestigationAssignment]:
        """Currently active (not yet relieved) assignments for a case."""
        if await self.cases.get_by_pk(id=case_id) is None:
            raise LookupError(f"CrimeRecord {case_id} not found")
        return await self.assignments.get_active_by_case(case_id)

    async def list_by_officer(
        self, officer_person_id: uuid.UUID
    ) -> list[InvestigationAssignment]:
        """Every assignment ever made to a given officer, across cases."""
        if await self.officer_details.get_by_pk(person_id=officer_person_id) is None:
            raise LookupError(f"OfficerDetail {officer_person_id} not found")
        return await self.assignments.get_by_officer(officer_person_id)

    async def update_assignment(
        self,
        assignment_id: uuid.UUID,
        payload: InvestigationAssignmentUpdate,
    ) -> InvestigationAssignment:
        """
        Apply a partial update (role/relieved_date) to an
        InvestigationAssignment. For relieving an officer via the
        current time, prefer `relieve_officer` below. Re-syncs its
        INVESTIGATES edge to Neo4j afterward.
        """
        assignment = await self.get_assignment(assignment_id)
        updates = payload.model_dump(exclude_unset=True)
        assignment = await self.assignments.update(assignment, **updates)
        sync_investigation_assignment(assignment)
        return assignment

    async def relieve_officer(
        self, assignment_id: uuid.UUID
    ) -> InvestigationAssignment:
        """
        Relieve an officer from an assignment, stamping `relieved_date`.
        Re-syncs its INVESTIGATES edge to Neo4j afterward.
        """
        assignment = await self.get_assignment(assignment_id)
        if assignment.relieved_date is not None:
            raise ValueError(f"InvestigationAssignment {assignment_id} already relieved")
        assignment = await self.assignments.update(
            assignment, relieved_date=datetime.now(timezone.utc).replace(tzinfo=None)
        )
        sync_investigation_assignment(assignment)
        return assignment