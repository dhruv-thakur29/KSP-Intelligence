"""
Shared Python enums used by ORM models.

Each enum subclasses `str` so members behave as plain strings (JSON-safe
for future Pydantic schemas, readable in logs and reprs) while still
giving Python-side type safety and IDE autocomplete. Every enum here is
mapped in its owning model with `native_enum=False`, so the database
column is VARCHAR + CHECK, not a native Postgres ENUM type — consistent
with the Phase 3 blueprint's naming-convention decision (Section 7):
native enums are costly to alter mid-hackathon, and a CHECK constraint
gives the same data integrity without that cost.
"""

import enum


class Gender(str, enum.Enum):
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"
    UNDISCLOSED = "undisclosed"


class PersonStatus(str, enum.Enum):
    """
    Lifecycle status for a person's role-specific record. Currently used
    by OfficerDetail.status (active service / on leave / retired).
    Named generically rather than "OfficerStatus" since CriminalDetail
    or VictimDetail may need an equivalent active/inactive concept later
    (e.g. a victim record archived after case closure) — one shared enum
    avoids three near-identical ones if that happens.
    """

    ACTIVE = "active"
    ON_LEAVE = "on_leave"
    RETIRED = "retired"


class OfficerRank(str, enum.Enum):
    """
    Not an exhaustive list of every rank in Indian policing — sized for
    hackathon scope. Extend as needed; adding a member here is a pure
    addition, no migration-breaking change to existing rows.
    """

    CONSTABLE = "constable"
    HEAD_CONSTABLE = "head_constable"
    ASSISTANT_SUB_INSPECTOR = "assistant_sub_inspector"
    SUB_INSPECTOR = "sub_inspector"
    INSPECTOR = "inspector"
    DEPUTY_SUPERINTENDENT = "deputy_superintendent"
    SUPERINTENDENT = "superintendent"
    INSPECTOR_GENERAL = "inspector_general"
