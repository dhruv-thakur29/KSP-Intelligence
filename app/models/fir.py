"""
FIR model — the complaint/registration stage.

The statutory First Information Report: the legal document that opens
an investigation. Distinct from CrimeRecord (app/models/case.py), which
represents the operational investigation that follows. Association
tables (FIR_Accused, FIR_Victim, FIR_Category) are deferred to the next
phase, per scope.
"""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.database.base import Base
from app.database.mixins import TimestampMixin, UUIDMixin


class FIR(Base, UUIDMixin, TimestampMixin):
    """
    The formal First Information Report that initiates a case.

    Table name `fir` matches UUIDMixin's default derivation exactly
    (`fir_id`), so no __pk_name__ override is needed here — unlike
    `police_station` in Phase 5/6.
    """

    __tablename__ = "fir"

    fir_number: Mapped[str] = mapped_column(unique=True)
    station_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("police_station.station_id"))
    filed_by_officer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("officer_detail.person_id")
    )
    date_filed: Mapped[datetime] = mapped_column(
        server_default=func.now(), default=func.now()
    )
    complainant_statement: Mapped[str | None] = mapped_column(default=None)

    # One-directional — see phase explanation. Target classes resolved by
    # string name via the shared mapper registry, not by importing
    # reference.py / person.py here.
    station: Mapped["PoliceStation"] = relationship()
    filed_by_officer: Mapped["OfficerDetail"] = relationship()

    # 1:1 with CrimeRecord. The FK actually lives on crime_record.fir_id
    # (see case.py) — this is the reverse side of that relationship,
    # bidirectional since both models are introduced in this same phase.
    case: Mapped["CrimeRecord | None"] = relationship(back_populates="fir", uselist=False)

    def __repr__(self) -> str:
        return f"FIR(id={self.id!r}, fir_number={self.fir_number!r}, station_id={self.station_id!r})"
