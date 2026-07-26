"""
Application-wide logging configuration.

Kept separate from config.py because logging setup is an imperative
action (mutates the logging module's global state), not a settings
value. main.py calls setup_logging() once at startup.
"""

import logging
import sys

from app.core.config import get_settings


def setup_logging() -> None:
    settings = get_settings()

    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
    )

    # Quiet noisy third-party loggers unless we're debugging.
    if not settings.debug:
        logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
