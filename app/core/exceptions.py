"""
Application-level exception types.

The service layer (Phase 10) deliberately raises only the two builtin
exception types `LookupError` (not found) and `ValueError` (validation /
business-rule violation) — see the module docstrings in
`app/services/*.py`. That contract is not changed here: this module adds
one project-specific exception, `DatabaseOperationError`, for the one
failure mode services don't and shouldn't model themselves (an
unexpected database error, e.g. connection loss), so the handlers in
`app/core/handlers.py` have something explicit to catch instead of a
bare `Exception`.
"""


class DatabaseOperationError(Exception):
    """
    Raised (wrapped) when an unexpected database-layer error occurs.

    Not raised by the repository/service layers directly today — they
    let SQLAlchemy exceptions propagate. It exists so `app/main.py` /
    `app/core/handlers.py` has a named type to catch and re-raise as,
    should a future caller want to translate a raw `SQLAlchemyError`
    into something with a clearer message before it reaches the generic
    handler.
    """

    def __init__(self, message: str = "A database error occurred") -> None:
        self.message = message
        super().__init__(message)
