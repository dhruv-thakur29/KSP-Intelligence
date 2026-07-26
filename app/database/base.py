"""
Declarative base and constraint naming convention.

Every model in the project inherits from `Base` defined here — not from
a `DeclarativeBase` subclassed ad hoc in each module — so there is exactly
one `MetaData` instance for the whole schema. Alembic autogenerate (Phase 5+)
diffs against this single `Base.metadata`; if models were split across
multiple unrelated `Base` classes, autogenerate would only ever see part
of the schema.

The naming convention below is the other half of why this file exists on
its own: Postgres will name an unnamed constraint something like
`fir_station_id_fkey` by default, and that generated name is not
deterministic across environments/Postgres versions. Alembic migrations
that reference constraints by name (to drop/alter them) become fragile
without an explicit convention. Fixing the convention once, here, is what
lets Section 7 of the Phase 3 blueprint ("naming conventions") actually be
enforced by the database driver rather than just followed by hand.
"""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

# %(table_name)s / %(column_0_name)s / %(referred_table_name)s are
# SQLAlchemy's standard naming-convention tokens — resolved automatically
# from each constraint's actual table/column at DDL-compile time.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Shared declarative base for every ORM model in the project."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
