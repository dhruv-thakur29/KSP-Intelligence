"""
Shared Pydantic field validators.

`NaiveUTCDatetime` normalizes an incoming datetime — timezone-aware or
not — to a naive UTC datetime before it reaches the ORM/DB layer.

Every "business date" column in this schema (`FIR.date_filed`,
`CrimeRecord.opened_date`, `CrimeTimelineEvent.event_date`,
`Evidence.collected_date`, `InvestigationAssignment.assigned_date` /
`relieved_date`) is a plain `TIMESTAMP WITHOUT TIME ZONE` — contrast
with `TimestampMixin`'s `created_at`/`updated_at`
(`DateTime(timezone=True)`, see `app/database/mixins.py`). asyncpg
refuses to bind a timezone-aware Python `datetime` into a naive
column (`DataError: can't subtract offset-naive and offset-aware
datetimes`), so any standards-compliant client sending an RFC3339
timestamp with an offset or trailing `Z` — the normal, expected shape
for a JSON API's datetime field — would get a 500 on write. This
normalizes at the schema boundary instead of changing the column type,
which would be a schema/migration change out of scope here.
"""

from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator


def _to_naive_utc(value: datetime) -> datetime:
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


# AfterValidator (not BeforeValidator): this must run *after* Pydantic
# parses the incoming JSON string into a `datetime` object — a
# `BeforeValidator` would still see the raw string at that point, so an
# `isinstance(value, datetime)` guard there would never match and the
# tz-aware value would pass through unnormalized.
NaiveUTCDatetime = Annotated[datetime, AfterValidator(_to_naive_utc)]
