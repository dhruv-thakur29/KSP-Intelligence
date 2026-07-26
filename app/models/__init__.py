"""
Central import point for all ORM model modules.

SQLAlchemy only registers a model with `Base.metadata` once its module
has actually been imported (mapping happens at class-body execution
time, not lazily on first use). Alembic's autogenerate (a later phase)
diffs against `Base.metadata`, so every model module must be imported
somewhere before Alembic runs — this file is that one place.

Import order here doesn't matter for relationship resolution — targets
declared as string forward references (e.g. relationship("CrimeRecord")
in fir.py) resolve against the shared mapper registry once all modules
below have been imported, not at each individual import statement.
Association models (FIRAccused, FIRVictim, FIRCategory,
InvestigationAssignment) are implemented in associations.py (Phase 8)
and imported last, since they're the only modules that reference every
other domain module.
"""

from app.models.reference import CrimeCategory, District, PoliceStation  # noqa: F401
from app.models.person import CriminalDetail, OfficerDetail, Person, VictimDetail  # noqa: F401
from app.models.fir import FIR  # noqa: F401
from app.models.case import CrimeRecord, CrimeTimelineEvent, Evidence  # noqa: F401
from app.models.associations import (  # noqa: F401
    FIRAccused,
    FIRCategory,
    FIRVictim,
    InvestigationAssignment,
)

__all__ = [
    "District",
    "PoliceStation",
    "CrimeCategory",
    "Person",
    "OfficerDetail",
    "CriminalDetail",
    "VictimDetail",
    "FIR",
    "CrimeRecord",
    "CrimeTimelineEvent",
    "Evidence",
    "FIRAccused",
    "FIRVictim",
    "FIRCategory",
    "InvestigationAssignment",
]