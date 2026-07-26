"""
Case management models: CrimeRecord (investigation stage),
CrimeTimelineEvent, Evidence.

InvestigationAssignment is deferred — it's an associative entity
(Officer <-> CrimeRecord), and this phase explicitly excludes
association tables.
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.database.base import Base
from app.database.mixins import TimestampMixin, UUIDMixin


class CrimeRecord(Base, UUIDMixin, TimestampMixin):
    """
    The operational investigation case. Separated from FIR because a
    case has a lifecycle (open/under investigation/chargesheeted/
    closed/cold) that outlives the static legal document that opened it.

    Table name is `crime_record`, but the Phase 3 blueprint's PK is
    `case_id`, not the mixin-derived `crime_record_id` — same kind of
    exception UUIDMixin's __pk_name__ was built for in Phase 6.
    """

    __tablename__ = "crime_record"
    __pk_name__ = "case_id"
    __table_args__ = (
        CheckConstraint(
            "status IN ('open', 'under_investigation', 'chargesheeted', 'closed', 'cold')",
            name="status_valid",
        ),
    )

    fir_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("fir.fir_id"), unique=True)
    # Denormalized per Phase 3 blueprint Section 8, exception 1 — a
    # deliberate read-optimization for district-level dashboards, not an
    # accidental duplication of fir -> station -> district.
    district_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("district.district_id"))
    status: Mapped[str] = mapped_column(default="open", server_default="open")
    opened_date: Mapped[datetime] = mapped_column(
        server_default=func.now(), default=func.now()
    )
    closed_date: Mapped[datetime | None] = mapped_column(default=None)
    summary: Mapped[str | None] = mapped_column(default=None)

    # 1:1 back to FIR — see fir.py for the forward side.
    fir: Mapped["FIR"] = relationship(back_populates="case", uselist=False)

    # One-directional — District isn't touched this phase (see explanation).
    district: Mapped["District"] = relationship()

    # 1:M, owned outright: a timeline event or evidence item has no
    # meaning detached from its case, so deleting a case cascades.
    timeline_events: Mapped[list["CrimeTimelineEvent"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )
    evidence_items: Mapped[list["Evidence"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"CrimeRecord(id={self.id!r}, fir_id={self.fir_id!r}, status={self.status!r})"


class CrimeTimelineEvent(Base, UUIDMixin, TimestampMixin):
    """
    A single chronological entry in a case's investigation history
    (FIR registered, arrest made, chargesheet filed, etc.).

    Table name `crime_timeline_event` does not match the blueprint's
    `event_id` PK either — same __pk_name__ override pattern as
    CrimeRecord above.
    """

    __tablename__ = "crime_timeline_event"
    __pk_name__ = "event_id"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('fir_registered', 'evidence_collected', 'arrest_made', "
            "'chargesheet_filed', 'hearing_held', 'case_closed', 'other')",
            name="event_type_valid",
        ),
    )

    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("crime_record.case_id"))
    event_type: Mapped[str]
    event_date: Mapped[datetime] = mapped_column(
        server_default=func.now(), default=func.now()
    )
    description: Mapped[str | None] = mapped_column(default=None)
    # Nullable per blueprint — not every event has a clear officer author
    # (some are system-generated, e.g. an automated status change).
    recorded_by_officer_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("officer_detail.person_id"), default=None
    )

    case: Mapped["CrimeRecord"] = relationship(back_populates="timeline_events")
    # One-directional — OfficerDetail isn't touched this phase.
    recorded_by_officer: Mapped["OfficerDetail | None"] = relationship()

    def __repr__(self) -> str:
        return f"CrimeTimelineEvent(id={self.id!r}, case_id={self.case_id!r}, event_type={self.event_type!r})"


class Evidence(Base, UUIDMixin, TimestampMixin):
    """
    A physical/digital/testimonial exhibit tied to a case.

    Table name `evidence` matches UUIDMixin's default derivation exactly
    (`evidence_id`) — no override needed.
    """

    __tablename__ = "evidence"
    __table_args__ = (
        CheckConstraint(
            "type IN ('physical', 'digital', 'testimonial')",
            name="type_valid",
        ),
    )

    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("crime_record.case_id"))
    type: Mapped[str]
    description: Mapped[str]
    collected_date: Mapped[datetime] = mapped_column(
        server_default=func.now(), default=func.now()
    )
    # Required per blueprint (not nullable) — chain-of-custody starts
    # with a specific collecting officer, unlike timeline events.
    collected_by_officer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("officer_detail.person_id")
    )
    storage_reference: Mapped[str | None] = mapped_column(default=None)

    case: Mapped["CrimeRecord"] = relationship(back_populates="evidence_items")
    collected_by_officer: Mapped["OfficerDetail"] = relationship()

    def __repr__(self) -> str:
        return f"Evidence(id={self.id!r}, case_id={self.case_id!r}, type={self.type!r})"
