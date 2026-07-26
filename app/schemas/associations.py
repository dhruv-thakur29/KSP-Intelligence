"""
Pydantic schemas for the association models: FIRAccused, FIRVictim,
FIRCategory, InvestigationAssignment.

`arrest_status` and `role` are plain VARCHAR + CHECK columns in the ORM
(see `app/models/associations.py`), not Python enums, so each gets a
`Literal` here — same convention as `CrimeCategory.severity` in
`app/schemas/reference.py`.

FIRAccused, FIRVictim, and FIRCategory each use a composite primary key
(their two FK columns), so both FK fields are required and immutable in
every variant — an association row's identity *is* the pair it joins;
changing either FK would make it a different association, not an update
of the existing one. Update schemas for these three therefore only
expose their non-key attributes.
"""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.validators import NaiveUTCDatetime

# Mirrors the `arrest_status_valid` CHECK constraint on
# fir_accused.arrest_status.
FIRAccusedArrestStatus = Literal["named", "arrested", "absconding", "discharged"]

# Mirrors the `role_valid` CHECK constraint on
# investigation_assignment.role.
InvestigationAssignmentRole = Literal[
    "investigating_officer", "supervising_officer", "assisting_officer"
]


# --------------------------------------------------------------------------
# FIRAccused
# --------------------------------------------------------------------------


class FIRAccusedBase(BaseModel):
    """Fields shared by every FIRAccused schema variant."""

    fir_id: uuid.UUID
    person_id: uuid.UUID
    arrest_status: FIRAccusedArrestStatus = "named"
    remarks: str | None = None


class FIRAccusedCreate(FIRAccusedBase):
    """
    Payload to create an FIRAccused row. `arrest_status` has a server
    default, so it is inherited as optional-with-default from
    FIRAccusedBase.
    """


class FIRAccusedUpdate(BaseModel):
    """
    Partial update payload for FIRAccused. `fir_id` / `person_id` are
    excluded — see module docstring.
    """

    arrest_status: FIRAccusedArrestStatus | None = None
    remarks: str | None = None


class FIRAccusedResponse(FIRAccusedBase):
    """FIRAccused as returned by the API, including server-managed fields."""

    model_config = ConfigDict(from_attributes=True)

    created_at: datetime
    updated_at: datetime


# --------------------------------------------------------------------------
# FIRVictim
# --------------------------------------------------------------------------


class FIRVictimBase(BaseModel):
    """Fields shared by every FIRVictim schema variant."""

    fir_id: uuid.UUID
    person_id: uuid.UUID
    is_complainant: bool = False
    statement_recorded: bool = False


class FIRVictimCreate(FIRVictimBase):
    """
    Payload to create an FIRVictim row. Both flags have server
    defaults, so they are inherited as optional-with-default from
    FIRVictimBase.
    """


class FIRVictimUpdate(BaseModel):
    """
    Partial update payload for FIRVictim. `fir_id` / `person_id` are
    excluded — see module docstring.
    """

    is_complainant: bool | None = None
    statement_recorded: bool | None = None


class FIRVictimResponse(FIRVictimBase):
    """FIRVictim as returned by the API, including server-managed fields."""

    model_config = ConfigDict(from_attributes=True)

    created_at: datetime
    updated_at: datetime


# --------------------------------------------------------------------------
# FIRCategory
# --------------------------------------------------------------------------


class FIRCategoryBase(BaseModel):
    """Fields shared by every FIRCategory schema variant."""

    fir_id: uuid.UUID
    category_id: uuid.UUID
    is_primary_category: bool = False


class FIRCategoryCreate(FIRCategoryBase):
    """
    Payload to create an FIRCategory row. `is_primary_category` has a
    server default, so it is inherited as optional-with-default from
    FIRCategoryBase.
    """


class FIRCategoryUpdate(BaseModel):
    """
    Partial update payload for FIRCategory. `fir_id` / `category_id`
    are excluded — see module docstring.
    """

    is_primary_category: bool | None = None


class FIRCategoryResponse(FIRCategoryBase):
    """FIRCategory as returned by the API, including server-managed fields."""

    model_config = ConfigDict(from_attributes=True)

    created_at: datetime
    updated_at: datetime


# --------------------------------------------------------------------------
# InvestigationAssignment
# --------------------------------------------------------------------------


class InvestigationAssignmentBase(BaseModel):
    """Fields shared by every InvestigationAssignment schema variant."""

    case_id: uuid.UUID
    officer_person_id: uuid.UUID
    role: InvestigationAssignmentRole = "investigating_officer"


class InvestigationAssignmentCreate(InvestigationAssignmentBase):
    """
    Payload to create an InvestigationAssignment. `role` and
    `assigned_date` both have server defaults, so `role` is inherited
    as optional-with-default and `assigned_date` is added here as
    optional.
    """

    assigned_date: NaiveUTCDatetime | None = None


class InvestigationAssignmentUpdate(BaseModel):
    """
    Partial update payload for InvestigationAssignment. `case_id` and
    `officer_person_id` are excluded — reassigning an existing
    assignment row to a different case or officer is not a supported
    edit; create a new assignment instead (see the surrogate-key
    rationale in `app/models/associations.py`). `relieved_date` is the
    one field routinely updated after creation (relieving an officer).
    """

    role: InvestigationAssignmentRole | None = None
    relieved_date: NaiveUTCDatetime | None = None


class InvestigationAssignmentResponse(InvestigationAssignmentBase):
    """InvestigationAssignment as returned by the API, including server-managed fields."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    assigned_date: datetime
    relieved_date: datetime | None
    created_at: datetime
    updated_at: datetime