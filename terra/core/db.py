"""Database access, shaped for serverless.

WHY THIS LOOKS THE WAY IT DOES
------------------------------
The usual FastAPI pattern -- build an engine with a connection pool once at
import time and hold it for the process lifetime -- is wrong here. On Vercel
every invocation may be a cold start, the process may be frozen between
requests, and many instances run concurrently. A pool held at import time
either sits idle burning a Postgres connection slot or gets torn down
mid-flight.

So instead:

* No module-level connection, no module-level pool. Nothing connects at import.
* One connection is opened per request and closed when the response is sent.
* Connection *pooling* is the database provider's job, not ours. Point
  `DATABASE_URL` at Neon's `-pooler` endpoint, Supabase's port 6543, or a
  PgBouncer instance, and pooling happens upstream where it survives our
  process dying.

Switching provider is therefore a `.env` change and nothing else. There is no
provider-specific code anywhere in this repository. (Local development
currently points at a plain local Postgres; see `.env.example`.)

The one adjustment a pooler forces on us is disabling server-side prepared
statements -- psycopg auto-prepares a statement after it has been seen a few
times, and a transaction-mode pooler will hand the next EXECUTE to a different
backend that has never heard of it. `Settings.is_pooled_connection` detects
this from the DSN shape and `koneksi()` acts on it.
"""

from __future__ import annotations

import contextlib
import logging
from collections.abc import AsyncIterator

import psycopg
from psycopg import AsyncConnection, sql
from psycopg.rows import dict_row

from terra.core.config import get_settings
from terra.core.errors import LayananTidakTersedia

logger = logging.getLogger(__name__)


@contextlib.asynccontextmanager
async def koneksi() -> AsyncIterator[AsyncConnection]:
    """Open one short-lived connection, commit on success, roll back on error.

    Use this in scripts and background code. Request handlers get the same
    thing through the `get_conn` FastAPI dependency.
    """
    settings = get_settings()

    try:
        conn = await AsyncConnection.connect(
            settings.database_url,
            row_factory=dict_row,
            autocommit=False,
            connect_timeout=settings.db_connect_timeout,
        )
    except psycopg.OperationalError as exc:
        # A dead or unreachable database should surface as a clean 503 rather
        # than a 500 that looks like an application bug.
        logger.error("database connection failed: %s", exc)
        raise LayananTidakTersedia(
            "Tidak dapat terhubung ke basis data. Periksa DATABASE_URL."
        ) from exc

    if settings.is_pooled_connection:
        # See module docstring: prepared statements are unsafe behind a
        # transaction-mode pooler.
        conn.prepare_threshold = None

    try:
        async with conn.cursor() as cur:
            await cur.execute(
                sql.SQL("SET statement_timeout = {}").format(
                    sql.Literal(settings.db_statement_timeout_ms)
                )
            )
        yield conn
        await conn.commit()
    except BaseException:
        await conn.rollback()
        raise
    finally:
        await conn.close()


async def get_conn() -> AsyncIterator[AsyncConnection]:
    """FastAPI dependency: one connection per request, closed at response.

    Every repository in every module takes its connection from here, which is
    what keeps connection lifetime a single decision made in a single place.
    """
    async with koneksi() as conn:
        yield conn


async def cek_kesehatan() -> bool:
    """Cheap connectivity probe for the /health endpoint."""
    try:
        async with koneksi() as conn:
            async with conn.cursor() as cur:
                await cur.execute("SELECT 1")
                await cur.fetchone()
        return True
    except Exception:  # noqa: BLE001 -- health check reports, never raises
        return False
