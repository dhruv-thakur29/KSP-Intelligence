"""
Central import point for all repository modules.

Mirrors the pattern already established by `app/models/__init__.py`.
"""

from app.repositories.association_repository import (  # noqa: F401
    FIRAccusedRepository,
    FIRCategoryRepository,
    FIRVictimRepository,
    InvestigationAssignmentRepository,
)
from app.repositories.base import BaseRepository  # noqa: F401
from app.repositories.case_repository import (  # noqa: F401
    CrimeRecordRepository,
    CrimeTimelineEventRepository,
    EvidenceRepository,
)
from app.repositories.fir_repository import FIRRepository  # noqa: F401
from app.repositories.person_repository import (  # noqa: F401
    CriminalDetailRepository,
    OfficerDetailRepository,
    PersonRepository,
    VictimDetailRepository,
)
from app.repositories.reference_repository import (  # noqa: F401
    CrimeCategoryRepository,
    DistrictRepository,
    PoliceStationRepository,
)

__all__ = [
    "BaseRepository",
    "DistrictRepository",
    "PoliceStationRepository",
    "CrimeCategoryRepository",
    "PersonRepository",
    "OfficerDetailRepository",
    "CriminalDetailRepository",
    "VictimDetailRepository",
    "FIRRepository",
    "CrimeRecordRepository",
    "CrimeTimelineEventRepository",
    "EvidenceRepository",
    "FIRAccusedRepository",
    "FIRVictimRepository",
    "FIRCategoryRepository",
    "InvestigationAssignmentRepository",
]