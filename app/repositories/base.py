"""
Generic repository base class.

Every concrete repository (`ReferenceRepository`, `PersonRepository`, ...)
wraps a specific ORM model around this class rather than reimplementing
create/read/update/delete by hand. The primary-key handling here is what
makes that possible across a schema where the primary key attribute is
*not* uniform:

- UUIDMixin models expose a single Python attribute `id`, regardless of
  what the underlying database column is actually called (`case_id`,
  `station_id`, `assignment_id`, ...) — see `app/database/mixins.py`.
- Subtype models (`OfficerDetail`, `CriminalDetail`, `VictimDetail`) use
  their FK column itself as the primary key, exposed as `person_id`.
- Association objects (`FIRAccused`, `FIRVictim`, `FIRCategory`) use a
  composite primary key, exposed as two attributes (e.g. `fir_id` +
  `person_id`).

Rather than assume any of these shapes, `BaseRepository` asks SQLAlchemy's
mapper for the model's actual primary-key columns and translates each one
back to its mapped Python attribute name via
`Mapper.get_property_by_column`. `get_by_pk` / `exists` then accept
keyword arguments keyed by those attribute names — callers never need to
know whether a given model's PK is `id`, `person_id`, or a composite pair.

Per the Phase 10 repository requirements: every write method calls
`flush()`, never `commit()` (commit is a service/unit-of-work concern,
not a repository one) and never calls `refresh()` unless the caller
explicitly needs server-generated defaults reloaded.
"""

from collections.abc import Sequence
from typing import Any, Generic, TypeVar

from sqlalchemy import inspect, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.base import Base

ModelT = TypeVar("ModelT", bound=Base)


class BaseRepository(Generic[ModelT]):
    """
    Reusable async CRUD repository, generic over a single ORM model.

    Subclasses set `model` (either via `__init__` or a class-level
    override) and add only the query methods that are specific to that
    entity — anything already provided here (create/get_by_pk/get_all/
    update/delete/exists) should not be reimplemented downstream.
    """

    def __init__(self, session: AsyncSession, model: type[ModelT]) -> None:
        self.session = session
        self.model = model

    def _pk_attr_names(self) -> set[str]:
        """
        Resolve the model's primary-key *Python attribute* names, not its
        database column names — the two differ for every UUIDMixin model
        (e.g. column `case_id` maps to attribute `id`).
        """
        mapper = inspect(self.model)
        return {
            mapper.get_property_by_column(column).key
            for column in mapper.primary_key
        }

    def _validate_pk_kwargs(self, kwargs: dict[str, Any]) -> None:
        expected = self._pk_attr_names()
        provided = set(kwargs.keys())
        if provided != expected:
            raise ValueError(
                f"{self.model.__name__} primary key requires exactly "
                f"{sorted(expected)}, got {sorted(provided)}"
            )

    async def create(self, **kwargs: Any) -> ModelT:
        """Instantiate the model from kwargs, add it, and flush."""
        instance = self.model(**kwargs)
        self.session.add(instance)
        await self.session.flush()
        return instance

    async def get_by_pk(self, **kwargs: Any) -> ModelT | None:
        """
        Fetch a single row by primary key.

        `kwargs` must be exactly the model's primary-key attribute
        name(s) — e.g. `get_by_pk(id=some_uuid)` for a UUIDMixin model,
        or `get_by_pk(fir_id=..., person_id=...)` for a composite-key
        association object. `AsyncSession.get` accepts a dict keyed by
        attribute name for both scalar and composite primary keys, so no
        further translation is needed here.
        """
        self._validate_pk_kwargs(kwargs)
        return await self.session.get(self.model, kwargs)

    async def get_all(
        self, *, limit: int | None = None, offset: int | None = None
    ) -> Sequence[ModelT]:
        """Fetch all rows, with optional pagination."""
        stmt = select(self.model)
        if offset is not None:
            stmt = stmt.offset(offset)
        if limit is not None:
            stmt = stmt.limit(limit)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def update(self, instance: ModelT, **kwargs: Any) -> ModelT:
        """
        Apply attribute updates to an already-loaded ORM instance and
        flush. Plain ORM attribute assignment (not a Core `UPDATE`
        statement) so that SQLAlchemy's unit-of-work continues to own
        change tracking and any configured cascades keep working.
        """
        for key, value in kwargs.items():
            if not hasattr(instance, key):
                raise ValueError(
                    f"{self.model.__name__} has no attribute {key!r}"
                )
            setattr(instance, key, value)
        await self.session.flush()
        # `updated_at` (TimestampMixin) is `onupdate=func.now()` — a
        # server-computed value SQLAlchemy can't know without asking the
        # DB again. Left unrefreshed, the attribute stays expired and a
        # later read (e.g. Pydantic's `from_attributes` serialization)
        # triggers an implicit lazy-load, which raises `MissingGreenlet`
        # under an AsyncSession instead of silently blocking like it
        # would under a sync one.
        await self.session.refresh(instance)
        return instance

    async def delete(self, instance: ModelT) -> None:
        """Delete an already-loaded ORM instance and flush."""
        await self.session.delete(instance)
        await self.session.flush()

    async def exists(self, **kwargs: Any) -> bool:
        """
        Check for a row's existence by primary key without loading the
        full ORM instance into the session identity map.
        """
        self._validate_pk_kwargs(kwargs)
        conditions = [
            getattr(self.model, name) == value for name, value in kwargs.items()
        ]
        stmt = select(self.model.__table__.c[0]).where(*conditions).limit(1)
        result = await self.session.execute(stmt)
        return result.first() is not None
