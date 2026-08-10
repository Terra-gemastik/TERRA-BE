"""Analytics event log (PRD §12).

Append-only writes into `riwayat_aktivitas`. Any module may record an event;
`dashboard` reads them back. This is deliberately a core utility rather than a
module of its own -- it is cross-cutting instrumentation, not a feature, and
no module should have to depend on another one just to log that something
happened.

Recording an event must never break the request that triggered it. Each write
runs in a nested transaction (a SAVEPOINT), so if the insert fails the outer
transaction carrying the actual business change stays healthy.
"""

from __future__ import annotations

import logging
from enum import Enum
from typing import Any

from psycopg import AsyncConnection
from psycopg.types.json import Jsonb

logger = logging.getLogger(__name__)


class JenisPeristiwa(str, Enum):
    """The event names in PRD §12, verbatim."""

    classification_completed = "classification_completed"
    manual_fallback_used = "manual_fallback_used"
    recommendation_shown = "recommendation_shown"
    match_found = "match_found"
    match_empty = "match_empty"
    mismatch_report_filed = "mismatch_report_filed"
    card_shared = "card_shared"

    # Not in §12, but needed for the impact dashboard (PRD I-01/I-02) to have
    # something to count.
    offer_created = "offer_created"
    demand_created = "demand_created"
    transaction_completed = "transaction_completed"


async def catat(
    conn: AsyncConnection,
    jenis: JenisPeristiwa,
    *,
    id_pengguna: str | None = None,
    **properti: Any,
) -> None:
    """Record one analytics event. Never raises."""
    try:
        async with conn.transaction():
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO riwayat_aktivitas (id_pengguna, jenis_peristiwa, properti)
                    VALUES (%s, %s, %s)
                    """,
                    (id_pengguna, jenis.value, Jsonb(properti)),
                )
    except Exception as exc:  # noqa: BLE001 -- instrumentation is never fatal
        logger.warning("gagal mencatat peristiwa %s: %s", jenis.value, exc)
