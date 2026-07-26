"""
Pydantic schemas for the Person aggregate: Person, OfficerDetail,
CriminalDetail, VictimDetail.

Follows the same Base/Create/Update/Response pattern as
`app/schemas/reference.py`. Gender, PersonStatus, and OfficerRank are
reused directly from `app.models.enums` rather than redeclared — the ORM
column already validates against these exact members
(`validate_strings=True`), so a second, schema-local enum would just be
a second place for the two to drift apart.

`risk_level` on CriminalDetail is a plain VARCHAR + CHECK in the ORM (see
`app/models/person.py`), not a Python enum, so it gets a `Literal` here
instead — same convention as `CrimeCategory.severity` in
`app/schemas/reference.py`.

The three subtype schemas (OfficerDetail/CriminalDetail/VictimDetail) do
not include `person_id` in their Create variants: `person_id` is the
subtype's primary key *and* its FK to the parent Person, supplied by the
service layer (which already knows which Person it's attaching the
subtype to), not by the API caller filling in a form field twice.
"""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.models.enums import Gender, OfficerRank, PersonStatus

# Mirrors the `risk_level_valid` CHECK constraint on
# criminal_detail.risk_level.
CriminalRiskLevel = Literal["low", "medium", "high", "unknown"]

# --------------------------------------------------------------------------
# Person
# --------------------------------------------------------------------------


class PersonBase(BaseModel):
    """Fields shared by every Person schema variant."""

    full_name: str
    date_of_birth: date | None = None
    gender: Gender | None = None
    national_id_number: str | None = None
    photo_url: str | None = None


class PersonCreate(PersonBase):
    """Payload to create a Person."""


class PersonUpdate(BaseModel):
    """Partial update payload for Person."""

    full_name: str | None = None
    date_of_birth: date | None = None
    gender: Gender | None = None
    national_id_number: str | None = None
    photo_url: str | None = None


class PersonResponse(PersonBase):
    """Person as returned by the API, including server-managed fields."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class PersonWithDetailsResponse(PersonResponse):
    """
    Person response including its (optional) role-subtype records, for
    endpoints that eager-load `officer_detail` / `criminal_detail` /
    `victim_detail` (see `PersonRepository.get_with_role_details`) and
    want to return the full profile in one payload.
    """

    officer_detail: "OfficerDetailResponse | None" = None
    criminal_detail: "CriminalDetailResponse | None" = None
    victim_detail: "VictimDetailResponse | None" = None


# --------------------------------------------------------------------------
# OfficerDetail
# --------------------------------------------------------------------------


class OfficerDetailBase(BaseModel):
    """Fields shared by every OfficerDetail schema variant."""

    badge_number: str
    rank: OfficerRank
    station_id: uuid.UUID
    date_of_joining: date | None = None
    status: PersonStatus = PersonStatus.ACTIVE


class OfficerDetailCreate(OfficerDetailBase):
    """
    Payload to create an OfficerDetail. `status` has a server default,
    so it is inherited as optional-with-default from OfficerDetailBase.
    `person_id` is not accepted here — see module docstring.
    """


class OfficerDetailUpdate(BaseModel):
    """
    Partial update payload for OfficerDetail. `station_id` is included
    since officer transfers between stations are a normal update, not a
    structural change.
    """

    badge_number: str | None = None
    rank: OfficerRank | None = None
    station_id: uuid.UUID | None = None
    date_of_joining: date | None = None
    status: PersonStatus | None = None


class OfficerDetailResponse(OfficerDetailBase):
    """OfficerDetail as returned by the API, including server-managed fields."""

    model_config = ConfigDict(from_attributes=True)

    person_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


# --------------------------------------------------------------------------
# CriminalDetail
# --------------------------------------------------------------------------


class CriminalDetailBase(BaseModel):
    """Fields shared by every CriminalDetail schema variant."""

    alias: str | None = None
    risk_level: CriminalRiskLevel = "unknown"
    first_offense_date: date | None = None


class CriminalDetailCreate(CriminalDetailBase):
    """
    Payload to create a CriminalDetail. `risk_level` has a server
    default, so it is inherited as optional-with-default from
    CriminalDetailBase. `person_id` is not accepted here — see module
    docstring.
    """


class CriminalDetailUpdate(BaseModel):
    """Partial update payload for CriminalDetail."""

    alias: str | None = None
    risk_level: CriminalRiskLevel | None = None
    first_offense_date: date | None = None


class CriminalDetailResponse(CriminalDetailBase):
    """CriminalDetail as returned by the API, including server-managed fields."""

    model_config = ConfigDict(from_attributes=True)

    person_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


# --------------------------------------------------------------------------
# VictimDetail
# --------------------------------------------------------------------------


class VictimDetailBase(BaseModel):
    """Fields shared by every VictimDetail schema variant."""

    vulnerability_flag: bool = False
    support_services_referred: bool = False


class VictimDetailCreate(VictimDetailBase):
    """
    Payload to create a VictimDetail. Both fields have server defaults,
    so they are inherited as optional-with-default from
    VictimDetailBase. `person_id` is not accepted here — see module
    docstring.
    """


class VictimDetailUpdate(BaseModel):
    """Partial update payload for VictimDetail."""

    vulnerability_flag: bool | None = None
    support_services_referred: bool | None = None


class VictimDetailResponse(VictimDetailBase):
    """VictimDetail as returned by the API, including server-managed fields."""

    model_config = ConfigDict(from_attributes=True)

    person_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


PersonWithDetailsResponse.model_rebuild()
