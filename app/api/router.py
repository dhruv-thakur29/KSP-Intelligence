"""
Aggregate API router.

Combines every route module under `app/api/routes/` into a single
`APIRouter`, mounted once in `app/main.py` under `settings.api_v1_prefix`.
Route modules are included in the same dependency order used everywhere
else in the project (reference -> person -> fir -> case -> associations)
so the OpenAPI schema groups sensibly.
"""

from fastapi import APIRouter

from app.api.routes import association, auth, case, fir, person, reference

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(reference.router)
api_router.include_router(person.router)
api_router.include_router(fir.router)
api_router.include_router(case.router)
api_router.include_router(association.router)