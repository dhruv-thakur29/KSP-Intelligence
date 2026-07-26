"""
Phase 8 – Association models: FIRAccused, FIRVictim, FIRCategory,
InvestigationAssignment.

All four are association *objects*, not bare junction tables: each one
carries attributes beyond the two foreign keys it joins, which is
exactly the situation the association-object pattern (rather than a
plain `Table("fir_category", ...)`) exists for.

Every relationship here is one-directional, resolved by string name
against the shared mapper registry — the same pattern already used for
`FIR.station`, `FIR.filed_by_officer`, `OfficerDetail.station`, and
`CrimeRecord.district` in earlier phases. That means FIR, Person,
CrimeRecord, CrimeCategory, and OfficerDetail do not need a reverse
`back_populates` collection added to them, so none of their files are
touched this phase.
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.database.base import Base
from app.database.mixins import TimestampMixin, UUIDMixin


class FIRAccused(Base, TimestampMixin):
    """
    Associates a Person (in their accused/suspect capacity) with the FIR
    naming them.

    `fir_id` + `person_id` together are the primary key — a person is
    either named as accused in a given FIR or they aren't; there is no
    business reason for the same pair to repeat. Deliberately does not
    use UUIDMixin, the same reasoning `OfficerDetail`/`CriminalDetail`/
    `VictimDetail` already use for their shared-PK/FK pattern.

    Points at `person.person_id`, not `criminal_detail.person_id`: an
    accused individual may not have a `CriminalDetail` row yet (e.g.
    named in an FIR before any criminal profile is opened), so anchoring
    to the aggregate root keeps this model valid regardless of whether
    that subtype record exists.
    """

    __tablename__ = "fir_accused"
    __table_args__ = (
        CheckConstraint(
            "arrest_status IN ('named', 'arrested', 'absconding', 'discharged')",
            name="arrest_status_valid",
        ),
    )

    fir_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("fir.fir_id"), primary_key=True
    )
    person_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("person.person_id"), primary_key=True
    )
    arrest_status: Mapped[str] = mapped_column(default="named", server_default="named")
    remarks: Mapped[str | None] = mapped_column(default=None)

    # One-directional — see module docstring.
    fir: Mapped["FIR"] = relationship()
    person: Mapped["Person"] = relationship()

    def __repr__(self) -> str:
        return (
            f"FIRAccused(fir_id={self.fir_id!r}, person_id={self.person_id!r}, "
            f"arrest_status={self.arrest_status!r})"
        )


class FIRVictim(Base, TimestampMixin):
    """
    Associates a Person (in their victim capacity) with the FIR that
    documents the offence against them.

    Composite `(fir_id, person_id)` primary key, same reasoning as
    `FIRAccused`. `is_complainant` exists because FIR currently only
    stores a free-text `complainant_statement` with no structured link
    to *which* person filed it — an FIR can have one complainant and
    additional victims who did not personally file the report.
    """

    __tablename__ = "fir_victim"

    fir_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("fir.fir_id"), primary_key=True
    )
    person_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("person.person_id"), primary_key=True
    )
    is_complainant: Mapped[bool] = mapped_column(default=False, server_default="false")
    statement_recorded: Mapped[bool] = mapped_column(
        default=False, server_default="false"
    )

    fir: Mapped["FIR"] = relationship()
    person: Mapped["Person"] = relationship()

    def __repr__(self) -> str:
        return (
            f"FIRVictim(fir_id={self.fir_id!r}, person_id={self.person_id!r}, "
            f"is_complainant={self.is_complainant!r})"
        )


class FIRCategory(Base, TimestampMixin):
    """
    Associates an FIR with the legal offence section(s) (IPC/BNS) it is
    filed under.

    Composite `(fir_id, category_id)` primary key: an FIR is filed under
    a given section at most once. `is_primary_category` distinguishes
    the lead section from secondary ones for statistics/dashboards,
    since a single FIR is routinely filed under several sections at
    once but reporting usually needs one designated as primary.
    """

    __tablename__ = "fir_category"

    fir_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("fir.fir_id"), primary_key=True
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("crime_category.crime_category_id"), primary_key=True
    )
    is_primary_category: Mapped[bool] = mapped_column(
        default=False, server_default="false"
    )

    fir: Mapped["FIR"] = relationship()
    category: Mapped["CrimeCategory"] = relationship()

    def __repr__(self) -> str:
        return (
            f"FIRCategory(fir_id={self.fir_id!r}, category_id={self.category_id!r}, "
            f"is_primary_category={self.is_primary_category!r})"
        )


class InvestigationAssignment(Base, UUIDMixin, TimestampMixin):
    """
    Associates an OfficerDetail with the CrimeRecord (investigation)
    they are assigned to.

    Unlike the three FIR association models above, this one uses a
    surrogate `assignment_id` (via UUIDMixin) instead of a composite
    `(case_id, officer_person_id)` key: an officer can be assigned to a
    case, relieved, and later reassigned to that same case (e.g. after a
    transfer or a supervisory review), and a composite PK on the same
    two columns would make that second assignment row impossible to
    insert. The surrogate key preserves that reassignment history.

    `__pk_name__` follows the same short-name exception already
    established for `police_station.station_id`, `crime_record.case_id`,
    and `crime_timeline_event.event_id` — the mixin's literal derivation
    would otherwise be the longer `investigation_assignment_id`.
    """

    __tablename__ = "investigation_assignment"
    __pk_name__ = "assignment_id"
    __table_args__ = (
        CheckConstraint(
            "role IN ('investigating_officer', 'supervising_officer', "
            "'assisting_officer')",
            name="role_valid",
        ),
    )

    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("crime_record.case_id"))
    officer_person_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("officer_detail.person_id")
    )
    role: Mapped[str] = mapped_column(
        default="investigating_officer", server_default="investigating_officer"
    )
    assigned_date: Mapped[datetime] = mapped_column(
        server_default=func.now(), default=func.now()
    )
    relieved_date: Mapped[datetime | None] = mapped_column(default=None)

    # One-directional — see module docstring.
    case: Mapped["CrimeRecord"] = relationship()
    officer: Mapped["OfficerDetail"] = relationship()

    def __repr__(self) -> str:
        return (
            f"InvestigationAssignment(id={self.id!r}, case_id={self.case_id!r}, "
            f"officer_person_id={self.officer_person_id!r}, role={self.role!r})"
        )