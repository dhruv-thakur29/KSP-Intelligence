"""
Pydantic schemas for the reference/lookup models: District, PoliceStation,
CrimeCategory.

Each model gets a Base/Create/Update/Response set:

- Base: fields shared by every schema variant for that model.
- Create: Base plus any FK/required fields needed to insert a new row.
  Columns with a server default (e.g. `District.state`) stay optional
  here so the caller can omit them and let Postgres fill them in.
- Update: every field optional, for partial (PATCH-style) updates.
  Immutable/identity fields are not exposed here.
- Response: Base plus server-populated fields (`id`, `created_at`,
  `updated_at`), built with `from_attributes=True` so it can be
  constructed directly from an ORM instance.
"""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

# --------------------------------------------------------------------------
# District
# --------------------------------------------------------------------------


class DistrictBase(BaseModel):
    """Fields shared by every District schema variant."""

    name: str
    state: str = "Karnataka"
    code: str


class DistrictCreate(DistrictBase):
    """Payload to create a District. `state` has a server default, so it
    is inherited as optional-with-default from DistrictBase."""


class DistrictUpdate(BaseModel):
    """Partial update payload for District. Nothing is immutable here."""

    name: str | None = None
    state: str | None = None
    code: str | None = None


class DistrictResponse(DistrictBase):
    """District as returned by the API, including server-managed fields."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime


# --------------------------------------------------------------------------
# PoliceStation
# --------------------------------------------------------------------------


class PoliceStationBase(BaseModel):
    """Fields shared by every PoliceStation schema variant."""

    district_id: uuid.UUID
    address_id: uuid.UUID | None = None
    name: str
    jurisdiction_area: str | None = None
    contact_number: str | None = None


class PoliceStationCreate(PoliceStationBase):
    """Payload to create a PoliceStation."""


class PoliceStationUpdate(BaseModel):
    """
    Partial update payload for PoliceStation. `district_id` is
    deliberately excluded — reassigning a station to a different
    district is a structural change, not a routine field edit.
    """

    address_id: uuid.UUID | None = None
    name: str | None = None
    jurisdiction_area: str | None = None
    contact_number: str | None = None


class PoliceStationResponse(PoliceStationBase):
    """PoliceStation as returned by the API, including server-managed fields."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime


# --------------------------------------------------------------------------
# CrimeCategory
# --------------------------------------------------------------------------

# Mirrors the `severity_valid` CHECK constraint on crime_category.severity
# — severity is a plain VARCHAR + CHECK in the ORM (app/models/reference.py),
# not a Python enum, so Literal is the schema-layer equivalent.
CrimeCategorySeverity = Literal["minor", "moderate", "severe", "critical"]


class CrimeCategoryBase(BaseModel):
    """Fields shared by every CrimeCategory schema variant."""

    code: str
    name: str
    severity: CrimeCategorySeverity


class CrimeCategoryCreate(CrimeCategoryBase):
    """Payload to create a CrimeCategory."""


class CrimeCategoryUpdate(BaseModel):
    """Partial update payload for CrimeCategory."""

    code: str | None = None
    name: str | None = None
    severity: CrimeCategorySeverity | None = None


class CrimeCategoryResponse(CrimeCategoryBase):
    """CrimeCategory as returned by the API, including server-managed fields."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
