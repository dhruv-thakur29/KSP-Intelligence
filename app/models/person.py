"""
Person aggregate: Person (aggregate root / supertype) plus its three
role subtypes — OfficerDetail, CriminalDetail, VictimDetail.

Supertype/subtype pattern (Phase 2 domain model, Section 0; Phase 3
blueprint): a single Person can be an officer, a criminal, a victim, or
any combination over time (e.g. a witness who later becomes a suspect),
without three unrelated identity records pretending to be different
people. Each subtype's primary key IS its foreign key to
person.person_id — see each class's docstring for why.

Addresses, phone numbers, FIRs, crime records, and evidence are out of
scope for this phase and are not referenced here.
"""

import uuid
from datetime import date

from sqlalchemy import CheckConstraint, Enum as SAEnum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.mixins import TimestampMixin, UUIDMixin
from app.models.enums import Gender, OfficerRank, PersonStatus


class Person(Base, UUIDMixin, TimestampMixin):
    """
    Aggregate root — attributes common to any human being in the system,
    regardless of role. Uses UUIDMixin because it needs its own,
    independently-generated identity; the three subtypes below reuse
    that identity rather than generating their own.
    """

    __tablename__ = "person"

    full_name: Mapped[str]
    date_of_birth: Mapped[date | None] = mapped_column(default=None)
    gender: Mapped[Gender | None] = mapped_column(
        SAEnum(Gender, native_enum=False, validate_strings=True, name="gender"),
        default=None,
    )
    national_id_number: Mapped[str | None] = mapped_column(unique=True, default=None)
    photo_url: Mapped[str | None] = mapped_column(default=None)

    # Three optional 1:1 relationships — a Person may have zero, one, or
    # more than one of these simultaneously (a criminal can also be a
    # victim in a different case). uselist=False on each makes the
    # Python-side attribute a single object (or None), not a list,
    # matching the 1:1 cardinality enforced by the subtype's shared PK/FK.
    officer_detail: Mapped["OfficerDetail | None"] = relationship(
        back_populates="person", uselist=False, cascade="all, delete-orphan"
    )
    criminal_detail: Mapped["CriminalDetail | None"] = relationship(
        back_populates="person", uselist=False, cascade="all, delete-orphan"
    )
    victim_detail: Mapped["VictimDetail | None"] = relationship(
        back_populates="person", uselist=False, cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"Person(id={self.id!r}, full_name={self.full_name!r})"


class OfficerDetail(Base, TimestampMixin):
    """
    Role-specific data for a Person who is a police officer.

    person_id is both the primary key and the foreign key to
    person.person_id — there is no separate surrogate key, so an
    OfficerDetail row cannot exist without its Person row, and a Person
    cannot have two OfficerDetail rows. Deliberately does not use
    UUIDMixin (see module docstring).
    """

    __tablename__ = "officer_detail"

    person_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("person.person_id"), primary_key=True
    )
    badge_number: Mapped[str] = mapped_column(unique=True)
    rank: Mapped[OfficerRank] = mapped_column(
        SAEnum(OfficerRank, native_enum=False, validate_strings=True, name="officer_rank")
    )
    # police_station already exists (Phase 5) — real FK, not deferred.
    station_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("police_station.station_id"))
    date_of_joining: Mapped[date | None] = mapped_column(default=None)
    status: Mapped[PersonStatus] = mapped_column(
        SAEnum(PersonStatus, native_enum=False, validate_strings=True, name="person_status"),
        default=PersonStatus.ACTIVE,
        server_default=PersonStatus.ACTIVE.value,
    )

    person: Mapped["Person"] = relationship(back_populates="officer_detail")
    # One-directional: PoliceStation gets no back-reference this phase —
    # see explanation above. Target resolved by string name, not import,
    # to avoid a person.py <-> reference.py circular import.
    station: Mapped["PoliceStation"] = relationship()

    def __repr__(self) -> str:
        return (
            f"OfficerDetail(person_id={self.person_id!r}, "
            f"badge_number={self.badge_number!r}, rank={self.rank!r})"
        )


class CriminalDetail(Base, TimestampMixin):
    """
    Role-specific data for a Person who is a suspect/accused/convict.

    person_id is both primary key and foreign key, same reasoning as
    OfficerDetail. `network_id` (link to a CriminalNetwork) is not
    included — CriminalNetwork is Post-MVP per the Phase 3 blueprint;
    adding that FK later is a pure additive column, not a redesign.
    """

    __tablename__ = "criminal_detail"
    __table_args__ = (
        CheckConstraint(
            "risk_level IN ('low', 'medium', 'high', 'unknown')",
            name="risk_level_valid",
        ),
    )

    person_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("person.person_id"), primary_key=True
    )
    alias: Mapped[str | None] = mapped_column(default=None)
    # Plain VARCHAR + CHECK, not an enum — only Gender, PersonStatus, and
    # OfficerRank were requested as Python enums this phase.
    risk_level: Mapped[str] = mapped_column(default="unknown", server_default="unknown")
    first_offense_date: Mapped[date | None] = mapped_column(default=None)

    person: Mapped["Person"] = relationship(back_populates="criminal_detail")

    def __repr__(self) -> str:
        return f"CriminalDetail(person_id={self.person_id!r}, risk_level={self.risk_level!r})"


class VictimDetail(Base, TimestampMixin):
    """
    Role-specific data for a Person who is a victim/complainant.

    person_id is both primary key and foreign key, same reasoning as
    OfficerDetail and CriminalDetail.
    """

    __tablename__ = "victim_detail"

    person_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("person.person_id"), primary_key=True
    )
    vulnerability_flag: Mapped[bool] = mapped_column(default=False, server_default="false")
    support_services_referred: Mapped[bool] = mapped_column(
        default=False, server_default="false"
    )

    person: Mapped["Person"] = relationship(back_populates="victim_detail")

    def __repr__(self) -> str:
        return (
            f"VictimDetail(person_id={self.person_id!r}, "
            f"vulnerability_flag={self.vulnerability_flag!r})"
        )
