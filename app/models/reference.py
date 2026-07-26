"""
Reference / lookup models: District, PoliceStation, CrimeCategory.

Phase 5 scope only. Address and PhoneNumber belong in this same module
per the Phase 3 folder structure but are not implemented yet — they're
added once the models that actually need them (Person, FIR) exist. Person
and FIR themselves are explicitly out of scope for this phase.
"""

import uuid

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.mixins import TimestampMixin, UUIDMixin


class District(Base, UUIDMixin, TimestampMixin):
    """
    Top-level administrative unit. Scopes police stations and is the
    level at which crime trends/hotspots get aggregated later.
    """

    __tablename__ = "district"

    name: Mapped[str] = mapped_column(unique=True)
    state: Mapped[str] = mapped_column(default="Karnataka", server_default="Karnataka")
    code: Mapped[str] = mapped_column(unique=True)

    # One-to-many: a district contains many stations. Declared here (not
    # just as a bare FK on PoliceStation) because "list all stations in
    # this district" is a first-class query the app needs — e.g. district
    # dashboards, station dropdowns scoped by district — not just a
    # theoretical join.
    stations: Mapped[list["PoliceStation"]] = relationship(
        back_populates="district",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"District(id={self.id!r}, name={self.name!r}, code={self.code!r})"


class PoliceStation(Base, UUIDMixin, TimestampMixin):
    """
    Jurisdictional unit that registers FIRs and hosts officers.

    `address_id` is intentionally a plain UUID column, not a ForeignKey,
    for now: the `Address` model doesn't exist yet (out of scope for this
    phase), and a ForeignKey to a table that isn't in `Base.metadata`
    would fail at DDL/migration time. It becomes a real
    ForeignKey("address.address_id") once Address is implemented — noted
    here so this isn't mistaken for an oversight.
    """

    __tablename__ = "police_station"
    # Phase 3 blueprint names this table's PK `station_id`, not the
    # mixin-derived `police_station_id` — see UUIDMixin's __pk_name__
    # override, added specifically for this exception.
    __pk_name__ = "station_id"
    __table_args__ = (
        UniqueConstraint("name", "district_id", name="name_district_id"),
    )

    district_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("district.district_id"),
    )
    address_id: Mapped[uuid.UUID | None] = mapped_column(default=None)
    name: Mapped[str]
    jurisdiction_area: Mapped[str | None] = mapped_column(default=None)
    contact_number: Mapped[str | None] = mapped_column(default=None)

    # Many-to-one back-reference. Exists so code holding a PoliceStation
    # (e.g. rendering a station's detail page) can reach `station.district`
    # directly instead of a separate lookup by district_id.
    district: Mapped["District"] = relationship(back_populates="stations")

    def __repr__(self) -> str:
        return f"PoliceStation(id={self.id!r}, name={self.name!r}, district_id={self.district_id!r})"


class CrimeCategory(Base, UUIDMixin, TimestampMixin):
    """
    Reference table of legal offence sections (IPC/BNS) used to classify
    FIRs. Standalone reference data — no relationships defined yet, since
    the only entity that would link to it (FIR, via the fir_category
    junction) isn't implemented until the FIR phase.
    """

    __tablename__ = "crime_category"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('minor', 'moderate', 'severe', 'critical')",
            name="severity_valid",
        ),
    )

    code: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    severity: Mapped[str]

    def __repr__(self) -> str:
        return f"CrimeCategory(id={self.id!r}, code={self.code!r}, severity={self.severity!r})"
