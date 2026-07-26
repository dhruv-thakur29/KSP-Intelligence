"""
Pydantic schemas for the FIR model.

Follows the same Base/Create/Update/Response pattern as the other schema
modules. `date_filed` has a server default (`func.now()`), so it stays
optional in `FIRCreate` — callers backfilling historical FIRs can still
supply it explicitly, but the common case (filing a new FIR today) can
omit it and let Postgres stamp it.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.validators import NaiveUTCDatetime

# --------------------------------------------------------------------------
# FIR
# --------------------------------------------------------------------------


class FIRBase(BaseModel):
    """Fields shared by every FIR schema variant."""

    fir_number: str
    station_id: uuid.UUID
    filed_by_officer_id: uuid.UUID
    complainant_statement: str | None = None


class FIRCreate(FIRBase):
    """
    Payload to create an FIR. `date_filed` has a server default, so it
    is optional here — omit it to let Postgres stamp the current time,
    or supply it explicitly when backfilling a historical record.
    """

    date_filed: NaiveUTCDatetime | None = None


class FIRUpdate(BaseModel):
    """
    Partial update payload for FIR. `station_id` and
    `filed_by_officer_id` are excluded — the station an FIR was
    registered at and the officer who filed it are historical facts of
    the record, not editable fields. `date_filed` is likewise excluded
    for the same reason.
    """

    fir_number: str | None = None
    complainant_statement: str | None = None


class FIRResponse(FIRBase):
    """FIR as returned by the API, including server-managed fields."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    date_filed: datetime
    created_at: datetime
    updated_at: datetime