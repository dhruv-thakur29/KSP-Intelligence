"""
API routes for the association models: FIRAccused, FIRVictim,
FIRCategory, InvestigationAssignment.

FIRAccused, FIRVictim, and FIRCategory are keyed by their composite
(fir_id, X_id) primary key, so their single-row GET/PATCH/DELETE routes
take both ids as path parameters rather than one surrogate id.
InvestigationAssignment uses a surrogate `assignment_id` instead (see
`app/models/associations.py`) and has no delete route — the service
layer only supports updating/relieving an assignment, not removing one
outright, so no route invents that capability.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from app.auth.dependencies import CurrentUserDep

from app.api.deps import (
    get_fir_accused_service,
    get_fir_category_service,
    get_fir_victim_service,
    get_investigation_assignment_service,
)
from app.schemas.associations import (
    FIRAccusedCreate,
    FIRAccusedResponse,
    FIRAccusedUpdate,
    FIRCategoryCreate,
    FIRCategoryResponse,
    FIRCategoryUpdate,
    FIRVictimCreate,
    FIRVictimResponse,
    FIRVictimUpdate,
    InvestigationAssignmentCreate,
    InvestigationAssignmentResponse,
    InvestigationAssignmentUpdate,
)
from app.services.association_service import (
    FIRAccusedService,
    FIRCategoryService,
    FIRVictimService,
    InvestigationAssignmentService,
)

router = APIRouter()

FIRAccusedServiceDep = Annotated[FIRAccusedService, Depends(get_fir_accused_service)]
FIRVictimServiceDep = Annotated[FIRVictimService, Depends(get_fir_victim_service)]
FIRCategoryServiceDep = Annotated[
    FIRCategoryService, Depends(get_fir_category_service)
]
InvestigationAssignmentServiceDep = Annotated[
    InvestigationAssignmentService, Depends(get_investigation_assignment_service)
]


# --- FIRAccused -------------------------------------------------------


@router.post(
    "/fir-accused",
    response_model=FIRAccusedResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["fir-accused"],
)
async def add_accused(payload: FIRAccusedCreate, service: FIRAccusedServiceDep, current_user: CurrentUserDep):
    """Name a Person as accused on an FIR."""
    return await service.add_accused(payload)


@router.get(
    "/firs/{fir_id}/accused",
    response_model=list[FIRAccusedResponse],
    tags=["fir-accused"],
)
async def list_accused_by_fir(fir_id: uuid.UUID, service: FIRAccusedServiceDep):
    """All persons named as accused on a given FIR."""
    return await service.list_by_fir(fir_id)


@router.get(
    "/persons/{person_id}/accused-in",
    response_model=list[FIRAccusedResponse],
    tags=["fir-accused"],
)
async def list_accused_by_person(person_id: uuid.UUID, service: FIRAccusedServiceDep):
    """Every FIR a given person has been named as accused on."""
    return await service.list_by_person(person_id)


@router.get(
    "/fir-accused/{fir_id}/{person_id}",
    response_model=FIRAccusedResponse,
    tags=["fir-accused"],
)
async def get_accused(
    fir_id: uuid.UUID, person_id: uuid.UUID, service: FIRAccusedServiceDep
):
    """Fetch a single FIRAccused row by its composite key."""
    return await service.get_accused(fir_id, person_id)


@router.patch(
    "/fir-accused/{fir_id}/{person_id}",
    response_model=FIRAccusedResponse,
    tags=["fir-accused"],
)
async def update_accused(
    fir_id: uuid.UUID,
    person_id: uuid.UUID,
    payload: FIRAccusedUpdate,
    service: FIRAccusedServiceDep,
 current_user: CurrentUserDep,):
    """Apply a partial update (arrest_status/remarks) to an FIRAccused row."""
    return await service.update_accused(fir_id, person_id, payload)


@router.delete(
    "/fir-accused/{fir_id}/{person_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["fir-accused"],
)
async def remove_accused(
    fir_id: uuid.UUID, person_id: uuid.UUID, service: FIRAccusedServiceDep, current_user: CurrentUserDep
):
    """Remove a person's accused association with an FIR."""
    await service.remove_accused(fir_id, person_id)


# --- FIRVictim ----------------------------------------------------------


@router.post(
    "/fir-victims",
    response_model=FIRVictimResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["fir-victims"],
)
async def add_victim(payload: FIRVictimCreate, service: FIRVictimServiceDep, current_user: CurrentUserDep):
    """Name a Person as victim on an FIR (at most one complainant per FIR)."""
    return await service.add_victim(payload)


@router.get(
    "/firs/{fir_id}/victims",
    response_model=list[FIRVictimResponse],
    tags=["fir-victims"],
)
async def list_victims_by_fir(fir_id: uuid.UUID, service: FIRVictimServiceDep):
    """All persons named as victims on a given FIR."""
    return await service.list_by_fir(fir_id)


@router.get(
    "/firs/{fir_id}/complainant",
    response_model=FIRVictimResponse,
    tags=["fir-victims"],
)
async def get_complainant(fir_id: uuid.UUID, service: FIRVictimServiceDep):
    """The FIRVictim row flagged as complainant for a given FIR."""
    return await service.get_complainant(fir_id)


@router.get(
    "/persons/{person_id}/victim-in",
    response_model=list[FIRVictimResponse],
    tags=["fir-victims"],
)
async def list_victims_by_person(person_id: uuid.UUID, service: FIRVictimServiceDep):
    """Every FIR a given person has been named as victim on."""
    return await service.list_by_person(person_id)


@router.get(
    "/fir-victims/{fir_id}/{person_id}",
    response_model=FIRVictimResponse,
    tags=["fir-victims"],
)
async def get_victim(
    fir_id: uuid.UUID, person_id: uuid.UUID, service: FIRVictimServiceDep
):
    """Fetch a single FIRVictim row by its composite key."""
    return await service.get_victim(fir_id, person_id)


@router.patch(
    "/fir-victims/{fir_id}/{person_id}",
    response_model=FIRVictimResponse,
    tags=["fir-victims"],
)
async def update_victim(
    fir_id: uuid.UUID,
    person_id: uuid.UUID,
    payload: FIRVictimUpdate,
    service: FIRVictimServiceDep,
 current_user: CurrentUserDep,):
    """Apply a partial update to an FIRVictim row."""
    return await service.update_victim(fir_id, person_id, payload)


@router.delete(
    "/fir-victims/{fir_id}/{person_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["fir-victims"],
)
async def remove_victim(
    fir_id: uuid.UUID, person_id: uuid.UUID, service: FIRVictimServiceDep, current_user: CurrentUserDep
):
    """Remove a person's victim association with an FIR."""
    await service.remove_victim(fir_id, person_id)


# --- FIRCategory --------------------------------------------------------


@router.post(
    "/fir-categories",
    response_model=FIRCategoryResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["fir-categories"],
)
async def add_category(payload: FIRCategoryCreate, service: FIRCategoryServiceDep, current_user: CurrentUserDep):
    """File an FIR under an offence category (at most one primary per FIR)."""
    return await service.add_category(payload)


@router.get(
    "/firs/{fir_id}/categories",
    response_model=list[FIRCategoryResponse],
    tags=["fir-categories"],
)
async def list_categories_by_fir(fir_id: uuid.UUID, service: FIRCategoryServiceDep):
    """All offence categories an FIR is filed under."""
    return await service.list_by_fir(fir_id)


@router.get(
    "/firs/{fir_id}/primary-category",
    response_model=FIRCategoryResponse,
    tags=["fir-categories"],
)
async def get_primary_category(fir_id: uuid.UUID, service: FIRCategoryServiceDep):
    """The FIRCategory row flagged as primary for a given FIR."""
    return await service.get_primary_category(fir_id)


@router.get(
    "/crime-categories/{category_id}/firs",
    response_model=list[FIRCategoryResponse],
    tags=["fir-categories"],
)
async def list_firs_by_category(
    category_id: uuid.UUID, service: FIRCategoryServiceDep
):
    """Every FIR filed under a given offence category."""
    return await service.list_by_category(category_id)


@router.get(
    "/fir-categories/{fir_id}/{category_id}",
    response_model=FIRCategoryResponse,
    tags=["fir-categories"],
)
async def get_category_link(
    fir_id: uuid.UUID, category_id: uuid.UUID, service: FIRCategoryServiceDep
):
    """Fetch a single FIRCategory row by its composite key."""
    return await service.get_category_link(fir_id, category_id)


@router.patch(
    "/fir-categories/{fir_id}/{category_id}",
    response_model=FIRCategoryResponse,
    tags=["fir-categories"],
)
async def update_category_link(
    fir_id: uuid.UUID,
    category_id: uuid.UUID,
    payload: FIRCategoryUpdate,
    service: FIRCategoryServiceDep,
 current_user: CurrentUserDep,):
    """Apply a partial update to an FIRCategory row."""
    return await service.update_category_link(fir_id, category_id, payload)


@router.delete(
    "/fir-categories/{fir_id}/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["fir-categories"],
)
async def remove_category(
    fir_id: uuid.UUID, category_id: uuid.UUID, service: FIRCategoryServiceDep, current_user: CurrentUserDep
):
    """Remove an offence category from an FIR."""
    await service.remove_category(fir_id, category_id)


# --- InvestigationAssignment ----------------------------------------------


@router.post(
    "/investigation-assignments",
    response_model=InvestigationAssignmentResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["investigation-assignments"],
)
async def assign_officer(
    payload: InvestigationAssignmentCreate,
    service: InvestigationAssignmentServiceDep,
 current_user: CurrentUserDep,):
    """Assign an officer to a case (rejects a duplicate active assignment)."""
    return await service.assign_officer(payload)


@router.get(
    "/crime-records/{case_id}/assignments",
    response_model=list[InvestigationAssignmentResponse],
    tags=["investigation-assignments"],
)
async def list_assignments_by_case(
    case_id: uuid.UUID, service: InvestigationAssignmentServiceDep
):
    """Every assignment ever made against a case, past and present."""
    return await service.list_by_case(case_id)


@router.get(
    "/crime-records/{case_id}/assignments/active",
    response_model=list[InvestigationAssignmentResponse],
    tags=["investigation-assignments"],
)
async def list_active_assignments_by_case(
    case_id: uuid.UUID, service: InvestigationAssignmentServiceDep
):
    """Currently active (not yet relieved) assignments for a case."""
    return await service.list_active_by_case(case_id)


@router.get(
    "/officer-details/{officer_person_id}/assignments",
    response_model=list[InvestigationAssignmentResponse],
    tags=["investigation-assignments"],
)
async def list_assignments_by_officer(
    officer_person_id: uuid.UUID, service: InvestigationAssignmentServiceDep
):
    """Every assignment ever made to a given officer, across cases."""
    return await service.list_by_officer(officer_person_id)


@router.get(
    "/investigation-assignments/{assignment_id}",
    response_model=InvestigationAssignmentResponse,
    tags=["investigation-assignments"],
)
async def get_assignment(
    assignment_id: uuid.UUID, service: InvestigationAssignmentServiceDep
):
    """Fetch a single InvestigationAssignment by id."""
    return await service.get_assignment(assignment_id)


@router.patch(
    "/investigation-assignments/{assignment_id}",
    response_model=InvestigationAssignmentResponse,
    tags=["investigation-assignments"],
)
async def update_assignment(
    assignment_id: uuid.UUID,
    payload: InvestigationAssignmentUpdate,
    service: InvestigationAssignmentServiceDep,
 current_user: CurrentUserDep,):
    """Apply a partial update (role/relieved_date) to an InvestigationAssignment."""
    return await service.update_assignment(assignment_id, payload)


@router.post(
    "/investigation-assignments/{assignment_id}/relieve",
    response_model=InvestigationAssignmentResponse,
    tags=["investigation-assignments"],
)
async def relieve_officer(
    assignment_id: uuid.UUID, service: InvestigationAssignmentServiceDep, current_user: CurrentUserDep
):
    """Relieve an officer from an assignment, stamping relieved_date."""
    return await service.relieve_officer(assignment_id)