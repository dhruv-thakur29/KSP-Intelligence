"""
Services for the case-management models: CrimeRecord,
CrimeTimelineEvent, Evidence.

Houses the two flagship business rules called out in the Phase 10
requirements:

- `CrimeRecordService.create_crime_record` derives `district_id` from
  the parent FIR's station when the caller omits it (FIR -> station ->
  district), rather than requiring every caller to look that up itself.
- `CrimeRecordService.close_case` sets `closed_date` automatically —
  callers set the case's status to `closed`, not a timestamp.

Raises only `LookupError` and `ValueError`, per the Phase 10 service
requirements.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.case import CrimeRecord, CrimeTimelineEvent, Evidence
from app.neo4j.sync import sync_case
from app.repositories.case_repository import (
    CrimeRecordRepository,
    CrimeTimelineEventRepository,
    EvidenceRepository,
)
from app.repositories.fir_repository import FIRRepository
from app.repositories.person_repository import OfficerDetailRepository
from app.repositories.reference_repository import DistrictRepository, PoliceStationRepository
from app.schemas.case import (
    CrimeRecordCreate,
    CrimeRecordUpdate,
    CrimeTimelineEventCreate,
    CrimeTimelineEventUpdate,
    EvidenceCreate,
    EvidenceUpdate,
)

# Statuses that mark a case as no longer active — closing from either
# still stamps closed_date; there is no business reason to require the
# caller pass through "closed" specifically when marking a case "cold".
_TERMINAL_STATUSES = {"closed", "cold"}


class CrimeRecordService:
    """Business logic for CrimeRecord."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.cases = CrimeRecordRepository(session)
        self.firs = FIRRepository(session)
        self.stations = PoliceStationRepository(session)
        self.districts = DistrictRepository(session)

    async def create_crime_record(self, payload: CrimeRecordCreate) -> CrimeRecord:
        """
        Open a CrimeRecord against an FIR. Verifies the FIR exists and
        does not already have a case (the FK is unique), and derives
        `district_id` from the FIR's station when the caller omits it.
        Syncs the new :Case node (and its BASED_ON edge to the FIR) to
        Neo4j once the Postgres write succeeds (see
        `app.neo4j.sync.sync_case`).
        """
        fir = await self.firs.get_by_pk(id=payload.fir_id)
        if fir is None:
            raise LookupError(f"FIR {payload.fir_id} not found")
        if await self.cases.get_by_fir(payload.fir_id) is not None:
            raise ValueError(f"FIR {payload.fir_id} already has a CrimeRecord")

        data = payload.model_dump(exclude_unset=True)
        if not data.get("district_id"):
            station = await self.stations.get_by_pk(id=fir.station_id)
            if station is None:
                raise LookupError(f"PoliceStation {fir.station_id} not found")
            data["district_id"] = station.district_id
        else:
            if await self.districts.get_by_pk(id=data["district_id"]) is None:
                raise LookupError(f"District {data['district_id']} not found")

        case = await self.cases.create(**data)
        sync_case(case)
        return case

    async def get_case(self, case_id: uuid.UUID) -> CrimeRecord:
        """Fetch a CrimeRecord by id, raising if it does not exist."""
        case = await self.cases.get_by_pk(id=case_id)
        if case is None:
            raise LookupError(f"CrimeRecord {case_id} not found")
        return case

    async def get_case_with_details(self, case_id: uuid.UUID) -> CrimeRecord:
        """
        Fetch a CrimeRecord with its FIR, timeline, and evidence eagerly
        loaded, raising if it does not exist.
        """
        case = await self.cases.get_with_details(case_id)
        if case is None:
            raise LookupError(f"CrimeRecord {case_id} not found")
        return case

    async def list_cases(
        self, *, limit: int | None = None, offset: int | None = None
    ) -> list[CrimeRecord]:
        """List all cases, with optional pagination."""
        return list(await self.cases.get_all(limit=limit, offset=offset))

    async def list_by_district(self, district_id: uuid.UUID) -> list[CrimeRecord]:
        """List all cases attributed to a given district."""
        if await self.districts.get_by_pk(id=district_id) is None:
            raise LookupError(f"District {district_id} not found")
        return await self.cases.get_by_district(district_id)

    async def list_by_status(self, status: str) -> list[CrimeRecord]:
        """List all cases currently in a given lifecycle status."""
        return await self.cases.get_by_status(status)

    async def update_case(
        self, case_id: uuid.UUID, payload: CrimeRecordUpdate
    ) -> CrimeRecord:
        """
        Apply a partial update to a CrimeRecord. Routing a `status`
        update to a terminal status (`closed`/`cold`) through here still
        works, but does not stamp `closed_date` — use `close_case` for
        that; this method is for plain field edits (district
        correction, summary updates, non-terminal status changes). The
        :Case node in Neo4j is re-synced afterward.
        """
        case = await self.get_case(case_id)
        updates = payload.model_dump(exclude_unset=True)
        if "district_id" in updates:
            if await self.districts.get_by_pk(id=updates["district_id"]) is None:
                raise LookupError(f"District {updates['district_id']} not found")
        case = await self.cases.update(case, **updates)
        sync_case(case)
        return case

    async def close_case(self, case_id: uuid.UUID) -> CrimeRecord:
        """
        Close a case: sets `status` to `closed` and stamps `closed_date`
        with the current time. The one place `closed_date` is ever set.
        The :Case node in Neo4j is re-synced afterward.
        """
        case = await self.get_case(case_id)
        if case.status in _TERMINAL_STATUSES:
            raise ValueError(f"CrimeRecord {case_id} is already {case.status!r}")
        case = await self.cases.update(
            case, status="closed", closed_date=datetime.now(timezone.utc).replace(tzinfo=None)
        )
        sync_case(case)
        return case

    async def delete_case(self, case_id: uuid.UUID) -> None:
        """
        Delete a CrimeRecord. Cascades to its timeline events and
        evidence items (see CrimeRecord model's
        `cascade="all, delete-orphan"`).
        """
        case = await self.get_case(case_id)
        await self.cases.delete(case)


class CrimeTimelineEventService:
    """Business logic for CrimeTimelineEvent."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.events = CrimeTimelineEventRepository(session)
        self.cases = CrimeRecordRepository(session)
        self.officer_details = OfficerDetailRepository(session)

    async def create_event(
        self, payload: CrimeTimelineEventCreate
    ) -> CrimeTimelineEvent:
        """
        Add a timeline event to a case. Verifies the case exists, and
        the recording officer exists when one is supplied (the column
        is nullable for system-generated events).
        """
        if await self.cases.get_by_pk(id=payload.case_id) is None:
            raise LookupError(f"CrimeRecord {payload.case_id} not found")
        if payload.recorded_by_officer_id is not None:
            officer = await self.officer_details.get_by_pk(
                person_id=payload.recorded_by_officer_id
            )
            if officer is None:
                raise LookupError(
                    f"OfficerDetail {payload.recorded_by_officer_id} not found"
                )
        return await self.events.create(**payload.model_dump(exclude_unset=True))

    async def get_event(self, event_id: uuid.UUID) -> CrimeTimelineEvent:
        """Fetch a CrimeTimelineEvent by id, raising if it does not exist."""
        event = await self.events.get_by_pk(id=event_id)
        if event is None:
            raise LookupError(f"CrimeTimelineEvent {event_id} not found")
        return event

    async def get_case_timeline(self, case_id: uuid.UUID) -> list[CrimeTimelineEvent]:
        """A case's full timeline, oldest first."""
        if await self.cases.get_by_pk(id=case_id) is None:
            raise LookupError(f"CrimeRecord {case_id} not found")
        return await self.events.get_by_case(case_id)

    async def list_by_event_type(self, event_type: str) -> list[CrimeTimelineEvent]:
        """All timeline events of a given type, across cases."""
        return await self.events.get_by_event_type(event_type)

    async def update_event(
        self, event_id: uuid.UUID, payload: CrimeTimelineEventUpdate
    ) -> CrimeTimelineEvent:
        """Apply a partial update to a CrimeTimelineEvent."""
        event = await self.get_event(event_id)
        updates = payload.model_dump(exclude_unset=True)
        if "recorded_by_officer_id" in updates and updates["recorded_by_officer_id"]:
            officer = await self.officer_details.get_by_pk(
                person_id=updates["recorded_by_officer_id"]
            )
            if officer is None:
                raise LookupError(
                    f"OfficerDetail {updates['recorded_by_officer_id']} not found"
                )
        return await self.events.update(event, **updates)

    async def delete_event(self, event_id: uuid.UUID) -> None:
        """Delete a CrimeTimelineEvent."""
        event = await self.get_event(event_id)
        await self.events.delete(event)


class EvidenceService:
    """Business logic for Evidence."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.evidence_items = EvidenceRepository(session)
        self.cases = CrimeRecordRepository(session)
        self.officer_details = OfficerDetailRepository(session)

    async def create_evidence(self, payload: EvidenceCreate) -> Evidence:
        """
        Log an evidence item against a case. Verifies the case and the
        collecting officer both exist — unlike CrimeTimelineEvent, the
        collecting officer is required (chain of custody starts with a
        named officer).
        """
        if await self.cases.get_by_pk(id=payload.case_id) is None:
            raise LookupError(f"CrimeRecord {payload.case_id} not found")
        officer = await self.officer_details.get_by_pk(
            person_id=payload.collected_by_officer_id
        )
        if officer is None:
            raise LookupError(
                f"OfficerDetail {payload.collected_by_officer_id} not found"
            )
        return await self.evidence_items.create(**payload.model_dump(exclude_unset=True))

    async def get_evidence(self, evidence_id: uuid.UUID) -> Evidence:
        """Fetch an Evidence item by id, raising if it does not exist."""
        item = await self.evidence_items.get_by_pk(id=evidence_id)
        if item is None:
            raise LookupError(f"Evidence {evidence_id} not found")
        return item

    async def get_case_evidence(self, case_id: uuid.UUID) -> list[Evidence]:
        """All evidence items collected for a given case."""
        if await self.cases.get_by_pk(id=case_id) is None:
            raise LookupError(f"CrimeRecord {case_id} not found")
        return await self.evidence_items.get_by_case(case_id)

    async def list_by_collecting_officer(
        self, officer_person_id: uuid.UUID
    ) -> list[Evidence]:
        """All evidence items collected by a given officer, across cases."""
        if await self.officer_details.get_by_pk(person_id=officer_person_id) is None:
            raise LookupError(f"OfficerDetail {officer_person_id} not found")
        return await self.evidence_items.get_by_collecting_officer(officer_person_id)

    async def update_evidence(
        self, evidence_id: uuid.UUID, payload: EvidenceUpdate
    ) -> Evidence:
        """Apply a partial update to an Evidence item."""
        item = await self.get_evidence(evidence_id)
        updates = payload.model_dump(exclude_unset=True)
        return await self.evidence_items.update(item, **updates)

    async def delete_evidence(self, evidence_id: uuid.UUID) -> None:
        """Delete an Evidence item."""
        item = await self.get_evidence(evidence_id)
        await self.evidence_items.delete(item)