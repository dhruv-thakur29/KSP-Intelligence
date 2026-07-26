"""
Global exception handlers.

The service layer raises only `LookupError` (not found) and `ValueError`
(bad input / business-rule violation) — see `app/services/*.py` module
docstrings. Routes never catch these themselves (per
`app/api/routes/reference.py`'s docstring: "LookupError/ValueError
raised by the service layer are translated to 404/400 responses by the
global exception handlers ... not caught here"). This module is that
translation layer, registered once in `app/main.py`.

FastAPI's own `RequestValidationError` (422, malformed request body/
query params) and `HTTPException` already produce sensible responses on
their own; the validation-error handler here only exists to normalize
the response *shape* to match the other handlers below.
"""

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.core.exceptions import DatabaseOperationError

logger = logging.getLogger(__name__)


def _error_response(status_code: int, message: str, *, detail: object = None) -> JSONResponse:
    body: dict[str, object] = {"error": True, "message": message}
    if detail is not None:
        body["detail"] = detail
    return JSONResponse(status_code=status_code, content=body)


async def lookup_error_handler(request: Request, exc: LookupError) -> JSONResponse:
    """A service couldn't find the requested resource -> 404."""
    return _error_response(status.HTTP_404_NOT_FOUND, str(exc) or "Resource not found")


async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
    """A service rejected the request on business-rule/validation grounds -> 400."""
    return _error_response(status.HTTP_400_BAD_REQUEST, str(exc) or "Invalid request")


async def validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """FastAPI/Pydantic request parsing failed -> 422, same response shape as the rest."""
    return _error_response(
        status.HTTP_422_UNPROCESSABLE_ENTITY,
        "Request validation failed",
        detail=exc.errors(),
    )


async def database_error_handler(
    request: Request, exc: SQLAlchemyError | DatabaseOperationError
) -> JSONResponse:
    """Anything from the DB driver/ORM we didn't anticipate -> 500, logged with detail."""
    logger.exception("Unhandled database error on %s %s", request.method, request.url.path)
    return _error_response(
        status.HTTP_500_INTERNAL_SERVER_ERROR, "A database error occurred"
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Last-resort catch-all so a bug never leaks a raw traceback to the client -> 500."""
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return _error_response(
        status.HTTP_500_INTERNAL_SERVER_ERROR, "Internal server error"
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register every handler above on the given FastAPI app instance."""
    app.add_exception_handler(LookupError, lookup_error_handler)
    app.add_exception_handler(ValueError, value_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(SQLAlchemyError, database_error_handler)
    app.add_exception_handler(DatabaseOperationError, database_error_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
