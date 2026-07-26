"""
Pydantic schemas for the case-management models: CrimeRecord,
CrimeTimelineEvent, Evidence.

`status`, `event_type`, and `type` are all plain VARCHAR + CHECK columns
in the ORM (see `app/models/case.py`), not Python enums, so each gets a
`Literal` here — same convention as `CrimeCategory.severity` in
`app/schemas/reference.py`.
"""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.fir import FIRResponse
from app.schemas.validators import NaiveUTCDatetime

# Mirrors the `status_valid` CHECK constraint on crime_record.status.
CrimeRecordStatus = Literal[
    "open", "under_investigation", "chargesheeted", "closed", "cold"
]

# Mirrors the `event_type_valid` CHECK constraint on
# crime_timeline_event.event_type.
CrimeTimelineEventType = Literal[
    "fir_registered",
    "evidence_collected",
    "arrest_made",
    "chargesheet_filed",
    "hearing_held",
    "case_closed",
    "other",
]

# Mirrors the `type_valid` CHECK constraint on evidence.type.
EvidenceType = Literal["physical", "digital", "testimonial"]


# --------------------------------------------------------------------------
# CrimeRecord
# --------------------------------------------------------------------------


class CrimeRecordBase(BaseModel):
    """Fields shared by every CrimeRecord schema variant."""

    fir_id: uuid.UUID
    district_id: uuid.UUID
    status: CrimeRecordStatus = "open"
    summary: str | None = None


class CrimeRecordCreate(CrimeRecordBase):
    """
    Payload to create a CrimeRecord. `status` and `opened_date` both
    have server defaults, so they stay optional here. `district_id` is
    likewise made optional (overriding CrimeRecordBase, where it is
    required for Response/Update purposes) so a caller can omit it and
    let the service layer derive it from the parent FIR's station — see
    `CrimeRecordService.create_crime_record` in
    `app/services/case_service.py`.
    """

    district_id: uuid.UUID | None = None
    opened_date: NaiveUTCDatetime | None = None


class CrimeRecordUpdate(BaseModel):
    """
    Partial update payload for CrimeRecord. `fir_id` is excluded — the
    FIR a case was opened from is immutable. `closed_date` is likewise
    excluded: it is set by the "close case" business rule, not edited
    directly by a caller.
    """

    district_id: uuid.UUID | None = None
    status: CrimeRecordStatus | None = None
    summary: str | None = None


class CrimeRecordResponse(CrimeRecordBase):
    """CrimeRecord as returned by the API, including server-managed fields."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    opened_date: datetime
    closed_date: datetime | None
    created_at: datetime
    updated_at: datetime


# --------------------------------------------------------------------------
# CrimeTimelineEvent
# --------------------------------------------------------------------------


class CrimeTimelineEventBase(BaseModel):
    """Fields shared by every CrimeTimelineEvent schema variant."""

    case_id: uuid.UUID
    event_type: CrimeTimelineEventType
    description: str | None = None
    recorded_by_officer_id: uuid.UUID | None = None


class CrimeTimelineEventCreate(CrimeTimelineEventBase):
    """
    Payload to create a CrimeTimelineEvent. `event_date` has a server
    default, so it stays optional here.
    """

    event_date: NaiveUTCDatetime | None = None


class CrimeTimelineEventUpdate(BaseModel):
    """
    Partial update payload for CrimeTimelineEvent. `case_id` is
    excluded — an event does not move to a different case after the
    fact.
    """

    event_type: CrimeTimelineEventType | None = None
    event_date: NaiveUTCDatetime | None = None
    description: str | None = None
    recorded_by_officer_id: uuid.UUID | None = None


class CrimeTimelineEventResponse(CrimeTimelineEventBase):
    """CrimeTimelineEvent as returned by the API, including server-managed fields."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_date: datetime
    created_at: datetime
    updated_at: datetime


# --------------------------------------------------------------------------
# Evidence
# --------------------------------------------------------------------------


class EvidenceBase(BaseModel):
    """Fields shared by every Evidence schema variant."""

    case_id: uuid.UUID
    type: EvidenceType
    description: str
    collected_by_officer_id: uuid.UUID
    storage_reference: str | None = None


class EvidenceCreate(EvidenceBase):
    """
    Payload to create an Evidence item. `collected_date` has a server
    default, so it stays optional here.
    """

    collected_date: NaiveUTCDatetime | None = None


class EvidenceUpdate(BaseModel):
    """
    Partial update payload for Evidence. `case_id` and
    `collected_by_officer_id` are excluded — which case an item was
    collected for, and who collected it, are chain-of-custody facts,
    not editable fields.
    """

    type: EvidenceType | None = None
    description: str | None = None
    storage_reference: str | None = None


class EvidenceResponse(EvidenceBase):
    """Evidence as returned by the API, including server-managed fields."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    collected_date: datetime
    created_at: datetime
    updated_at: datetime


# --------------------------------------------------------------------------
# Composite "with details" responses
# --------------------------------------------------------------------------
#
# Both endpoints below already eager-load these relationships in the
# repository (`CrimeRecordRepository.get_with_details`,
# `FIRRepository.get_with_case`) — these schemas are what actually
# surfaces that data in the response, mirroring the pattern already
# established by `PersonWithDetailsResponse` in `app/schemas/person.py`.
# `FIRWithCaseResponse` lives here (not in `app/schemas/fir.py`) purely
# to avoid a circular import: this module already needs `FIRResponse`
# for `CrimeRecordWithDetailsResponse.fir`, and `fir.py` has no reason
# to import anything from `case.py` in return.


class CrimeRecordWithDetailsResponse(CrimeRecordResponse):
    """CrimeRecord response including its eagerly-loaded FIR, timeline events, and evidence."""

    fir: FIRResponse | None = None
    timeline_events: list[CrimeTimelineEventResponse] = []
    evidence_items: list[EvidenceResponse] = []


class FIRWithCaseResponse(FIRResponse):
    """FIR response including its eagerly-loaded CrimeRecord (if one has been opened)."""

    case: CrimeRecordResponse | None = None