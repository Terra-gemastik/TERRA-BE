"""Application settings, read from environment variables.

Everything that might differ between a laptop and Vercel lives here. Notably
the Postgres provider: local Postgres, Neon, Supabase and any PgBouncer in
front of them are all just a different `DATABASE_URL`. No application code
knows or cares which one is in use.
"""

from __future__ import annotations

import pathlib
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Database ---------------------------------------------------------
    # Try POSTGRES_URL_NON_POOLING first (from Vercel-Supabase integration)
    # Fall back to DATABASE_URL if not set
    database_url: str = "postgresql://postgres:postgres@localhost:5432/terra"
    postgres_url_non_pooling: str | None = None
    db_connect_timeout: int = 10
    db_statement_timeout_ms: int = 8000
    
    @property
    def db_url(self) -> str:
        """Get the database URL, preferring non-pooling connection."""
        return self.postgres_url_non_pooling or self.database_url

    # --- Classification ---------------------------------------------------
    use_mock_classifier: bool = True
    confidence_threshold: float = 0.60

    # --- Matching ---------------------------------------------------------
    default_radius_km: int = 50
    geotag_tolerance_km: float = 25.0

    # --- Media / sharing --------------------------------------------------
    media_base_url: str = "https://media.terra.invalid/penawaran"
    app_deep_link_base: str = "terra://penawaran"

    # --- Editable rule files ----------------------------------------------
    rule_base_path: pathlib.Path = REPO_ROOT / "config" / "rule_base.yaml"
    shelf_life_path: pathlib.Path = REPO_ROOT / "config" / "shelf_life.yaml"


    @property
    def is_pooled_connection(self) -> bool:
        """Whether the DSN points at a connection pooler.

        Neon's pooled endpoint and Supabase/PgBouncer in transaction mode both
        break server-side prepared statements, so `core.db` disables statement
        preparation when this is true. Detection is by DSN shape because that
        is the only signal available -- see `core/db.py`.
        """
        dsn = self.database_url
        return "-pooler" in dsn or "pgbouncer=true" in dsn or ":6543" in dsn


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Cached settings.

    The cache is per-process. On Vercel a process is one (or a few)
    invocations, so this is effectively per-cold-start -- which is exactly the
    lifetime we want.
    """
    return Settings()
