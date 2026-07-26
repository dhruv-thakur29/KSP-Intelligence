"""
Service for the FIR model.

Raises only `LookupError` and `ValueError`, per the Phase 10 service
requirements.
"""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.fir import FIR
from app.neo4j.sync import sync_fir
from app.repositories.fir_repository import FIRRepository
from app.repositories.person_repository import OfficerDetailRepository
from app.repositories.reference_repository import PoliceStationRepository
from app.schemas.fir import FIRCreate, FIRUpdate


class FIRService:
    """Business logic for FIR."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.firs = FIRRepository(session)
        self.stations = PoliceStationRepository(session)
        self.officer_details = OfficerDetailRepository(session)

    async def create_fir(self, payload: FIRCreate) -> FIR:
        """
        Create an FIR. Verifies the filing station and the filing
        officer both exist, and rejects a duplicate `fir_number` up
        front. Syncs the new :FIR node (and its REGISTERED_AT edge to
        the station) to Neo4j once the Postgres write succeeds (see
        `app.neo4j.sync.sync_fir`).
        """
        if await self.stations.get_by_pk(id=payload.station_id) is None:
            raise LookupError(f"PoliceStation {payload.station_id} not found")
        if (
            await self.officer_details.get_by_pk(person_id=payload.filed_by_officer_id)
            is None
        ):
            raise LookupError(
                f"OfficerDetail {payload.filed_by_officer_id} not found"
            )
        if await self.firs.get_by_fir_number(payload.fir_number) is not None:
            raise ValueError(
                f"FIR with number {payload.fir_number!r} already exists"
            )
        fir = await self.firs.create(**payload.model_dump(exclude_unset=True))
        sync_fir(fir)
        return fir

    async def get_fir(self, fir_id: uuid.UUID) -> FIR:
        """Fetch an FIR by id, raising if it does not exist."""
        fir = await self.firs.get_by_pk(id=fir_id)
        if fir is None:
            raise LookupError(f"FIR {fir_id} not found")
        return fir

    async def get_fir_by_number(self, fir_number: str) -> FIR:
        """Fetch an FIR by its unique statutory FIR number."""
        fir = await self.firs.get_by_fir_number(fir_number)
        if fir is None:
            raise LookupError(f"FIR with number {fir_number!r} not found")
        return fir

    async def get_fir_with_case(self, fir_id: uuid.UUID) -> FIR:
        """Fetch an FIR with its CrimeRecord eagerly loaded."""
        fir = await self.firs.get_with_case(fir_id)
        if fir is None:
            raise LookupError(f"FIR {fir_id} not found")
        return fir

    async def list_firs(
        self, *, limit: int | None = None, offset: int | None = None
    ) -> list[FIR]:
        """List all FIRs, with optional pagination."""
        return list(await self.firs.get_all(limit=limit, offset=offset))

    async def list_by_station(self, station_id: uuid.UUID) -> list[FIR]:
        """List all FIRs registered at a given station."""
        if await self.stations.get_by_pk(id=station_id) is None:
            raise LookupError(f"PoliceStation {station_id} not found")
        return await self.firs.get_by_station(station_id)

    async def list_by_filing_officer(self, officer_person_id: uuid.UUID) -> list[FIR]:
        """List all FIRs filed by a given officer."""
        if await self.officer_details.get_by_pk(person_id=officer_person_id) is None:
            raise LookupError(f"OfficerDetail {officer_person_id} not found")
        return await self.firs.get_by_filing_officer(officer_person_id)

    async def list_intake_queue(self) -> list[FIR]:
        """FIRs that have not yet had a CrimeRecord opened against them."""
        return await self.firs.get_without_case()

    async def update_fir(self, fir_id: uuid.UUID, payload: FIRUpdate) -> FIR:
        """
        Apply a partial update to an FIR. `fir_number`, when changed, is
        checked for uniqueness the same way `create_fir` checks it. The
        :FIR node in Neo4j is re-synced afterward.
        """
        fir = await self.get_fir(fir_id)
        updates = payload.model_dump(exclude_unset=True)
        if "fir_number" in updates and updates["fir_number"] != fir.fir_number:
            if await self.firs.get_by_fir_number(updates["fir_number"]) is not None:
                raise ValueError(
                    f"FIR with number {updates['fir_number']!r} already exists"
                )
        fir = await self.firs.update(fir, **updates)
        sync_fir(fir)
        return fir

    async def delete_fir(self, fir_id: uuid.UUID) -> None:
        """
        Delete an FIR. Rejected once a CrimeRecord has been opened
        against it — FIR carries no delete cascade to CrimeRecord (see
        `app/models/fir.py`), so the investigation must be resolved or
        reassigned first.
        """
        fir = await self.get_fir_with_case(fir_id)
        if fir.case is not None:
            raise ValueError(
                f"FIR {fir_id} has an open CrimeRecord and cannot be deleted"
            )
        await self.firs.delete(fir)