"""
Centralized application settings.

All configuration is loaded from environment variables (via a .env file
in development). No other module should read os.environ directly —
everything goes through this Settings object so config has one source
of truth and is fully typed/validated at startup.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # --- App ---
    app_name: str = "Crime Intelligence Platform"
    app_env: str = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"

    # --- PostgreSQL ---
    postgres_user: str
    postgres_password: str
    postgres_host: str
    postgres_port: int = 5432
    postgres_db: str

    # --- Neo4j ---
    neo4j_uri: str
    neo4j_user: str
    neo4j_password: str

    # --- JWT / Auth ---
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    # No `User` table exists in the schema (Phase 5's models are
    # District/PoliceStation/Person/FIR/CrimeRecord/associations only —
    # see app/models/), and adding one is a schema change out of scope
    # for Phase 11's auth pass. Auth is therefore a single configured
    # service/admin account, not a DB-backed user table: these two
    # settings are its credentials. `admin_password_hash` is a bcrypt
    # hash (generate with `app.auth.password.hash_password`), never a
    # plaintext password, so it's safe to have a default for local dev.
    admin_username: str = "admin"
    admin_password_hash: str = (
        "$2b$12$vTMvRQuR2rbIcVu/na4BduLWpu8Xxu.DLrmlfDuQTQ64Ax1aoTbrK"  # "admin123"
    )

    # --- Logging ---
    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def postgres_dsn_async(self) -> str:
        """Async DSN used by the app's SQLAlchemy engine (asyncpg driver)."""
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def postgres_dsn_sync(self) -> str:
        """Sync DSN used by Alembic migrations (psycopg2 driver)."""
        return (
            f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


@lru_cache
def get_settings() -> Settings:
    """
    Cached settings accessor.

    Used as a FastAPI dependency (Depends(get_settings)) so settings are
    parsed once per process, not re-read on every request.
    """
    return Settings()
