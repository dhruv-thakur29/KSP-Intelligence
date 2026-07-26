"""
Reusable model mixins: UUIDMixin, TimestampMixin.

Both mixins use SQLAlchemy's `@declared_attr` so the *Python* attribute
name can stay generic (`id`) while the *database* column name follows
the Phase 3 blueprint's naming convention (`<table_name>_id`, never a
bare `id` — Section 7: "makes every join self-documenting"). Without
`declared_attr`, a plain class-level `mapped_column` would bind the same
literal column name to every table that uses the mixin, which is exactly
what the naming convention forbids.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, declared_attr, mapped_column
from sqlalchemy.sql import func


class UUIDMixin:
    """
    Adds a UUID primary key.

    - Python attribute is always `id`, so repositories/services can write
      `instance.id` generically regardless of which model they're holding.
    - Database column is `<table_name>_id` (e.g. `case_id`, `district_id`)
      by default, per the Phase 3 naming convention — achieved via `name=`
      on `mapped_column`, which decouples the ORM attribute name from the
      physical column name.
    - A model can override the derived name by setting a class-level
      `__pk_name__` before this mixin resolves it — needed for the one
      documented exception in the Phase 3 blueprint, `police_station`,
      whose PK is `station_id`, not the literal `police_station_id`.
    - Generation is server-side (`gen_random_uuid()`, requires the
      `pgcrypto` extension), matching the Phase 3 UUID strategy (Section 4):
      the default lives once, in the schema, rather than being
      re-implemented in every repository's insert path.

    Not used by subtype tables whose primary key is also a foreign key
    (e.g. `officer_detail.person_id`) — those declare their PK explicitly
    in the model itself, since a mixin can't express "PK that is also an
    FK to a specific other table."
    """

    __pk_name__: str | None = None

    @declared_attr
    def id(cls) -> Mapped[uuid.UUID]:
        pk_name = cls.__pk_name__ or f"{cls.__tablename__}_id"
        return mapped_column(
            PG_UUID(as_uuid=True),
            primary_key=True,
            server_default=text("gen_random_uuid()"),
            name=pk_name,
        )


class TimestampMixin:
    """
    Adds `created_at` / `updated_at`, both `TIMESTAMPTZ`, per the Phase 3
    timestamp strategy (Section 5):

    - `TIMESTAMPTZ` (timezone-aware), never naive `TIMESTAMP` — avoids the
      class of bugs where a naive timestamp gets silently reinterpreted in
      the wrong timezone by some future client or report.
    - `created_at` gets a server-side default (`now()`), so it's correct
      even for rows inserted outside the ORM (seed scripts, manual SQL).
    - `updated_at` uses SQLAlchemy's `onupdate=func.now()` rather than a
      Postgres trigger — the Phase 3 blueprint's explicit choice, so the
      update-on-write behavior is visible in the model layer the team is
      already reading, instead of hidden in DDL nobody thinks to check.
    """

    @declared_attr
    def created_at(cls) -> Mapped[datetime]:
        return mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )

    @declared_attr
    def updated_at(cls) -> Mapped[datetime]:
        return mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
            onupdate=func.now(),
        )
