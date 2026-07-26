"""
Central import point for all service modules.

Mirrors the pattern already established by `app/models/__init__.py`.
"""

from app.services.association_service import (  # noqa: F401
    FIRAccusedService,
    FIRCategoryService,
    FIRVictimService,
    InvestigationAssignmentService,
)
from app.services.case_service import (  # noqa: F401
    CrimeRecordService,
    CrimeTimelineEventService,
    EvidenceService,
)
from app.services.fir_service import FIRService  # noqa: F401
from app.services.person_service import (  # noqa: F401
    CriminalDetailService,
    OfficerDetailService,
    PersonService,
    VictimDetailService,
)
from app.services.reference_service import (  # noqa: F401
    CrimeCategoryService,
    DistrictService,
    PoliceStationService,
)

__all__ = [
    "DistrictService",
    "PoliceStationService",
    "CrimeCategoryService",
    "PersonService",
    "OfficerDetailService",
    "CriminalDetailService",
    "VictimDetailService",
    "FIRService",
    "CrimeRecordService",
    "CrimeTimelineEventService",
    "EvidenceService",
    "FIRAccusedService",
    "FIRVictimService",
    "FIRCategoryService",
    "InvestigationAssignmentService",
]