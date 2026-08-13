"""SQL for `kecocokan`."""

from __future__ import annotations

from psycopg import AsyncConnection
from psycopg.types.json import Jsonb


class KecocokanRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self._conn = conn

    async def simpan(
        self,
        *,
        id_kecocokan: str,
        id_penawaran: str,
        id_permintaan: str | None,
        id_pembeli: str,
        arah: str,
        jarak_km: float,
        skor_relevansi: float,
        alasan: dict,
    ) -> bool:
        """Record a match. Returns False if it was already recorded.

        The reverse scan can run more than once for the same offer (a retry, a
        re-published offer), and a buyer should not be notified twice for the
        same pairing -- hence ON CONFLICT DO NOTHING on the unique
        (id_penawaran, id_permintaan) pair.
        """
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO kecocokan (id_kecocokan, id_penawaran, id_permintaan,
                                       id_pembeli, arah, jarak_km, skor_relevansi, alasan)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id_penawaran, id_permintaan) DO NOTHING
                RETURNING id_kecocokan
                """,
                (
                    id_kecocokan,
                    id_penawaran,
                    id_permintaan,
                    id_pembeli,
                    arah,
                    jarak_km,
                    skor_relevansi,
                    Jsonb(alasan),
                ),
            )
            return await cur.fetchone() is not None

    async def simpan_banyak(self, baris: list[dict]) -> set[str]:
        """Record every match for one offer in a single statement.

        WHY THIS EXISTS
            `simpan` is one network round trip per match, and the reverse scan
            runs inside `POST /penawaran`. Against a managed Postgres in
            another region each round trip costs ~150-200ms, so a commodity
            with a dozen active demands spent several seconds here alone and
            the whole request exceeded the platform's function timeout. The
            work is identical; only the number of round trips changes.

        Returns the `id_permintaan` values that were newly inserted, so the
        caller can notify exactly those buyers. Pairings already recorded fall
        out via ON CONFLICT and are absent from the result -- which is what
        stops a buyer being notified twice for the same offer.
        """
        if not baris:
            return set()

        nilai: list = []
        petak: list[str] = []
        for b in baris:
            petak.append("(%s, %s, %s, %s, %s, %s, %s, %s)")
            nilai.extend(
                [
                    b["id_kecocokan"],
                    b["id_penawaran"],
                    b["id_permintaan"],
                    b["id_pembeli"],
                    b["arah"],
                    b["jarak_km"],
                    b["skor_relevansi"],
                    Jsonb(b["alasan"]),
                ]
            )

        async with self._conn.cursor() as cur:
            await cur.execute(
                f"""
                INSERT INTO kecocokan (id_kecocokan, id_penawaran, id_permintaan,
                                       id_pembeli, arah, jarak_km, skor_relevansi, alasan)
                VALUES {", ".join(petak)}
                ON CONFLICT (id_penawaran, id_permintaan) DO NOTHING
                RETURNING id_permintaan
                """,
                nilai,
            )
            return {r["id_permintaan"] for r in await cur.fetchall()}

    async def daftar_untuk_penawaran(self, id_penawaran: str) -> list[dict]:
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                SELECT id_kecocokan, id_penawaran, id_permintaan, id_pembeli,
                       arah, jarak_km, skor_relevansi, alasan, waktu_dibuat
                  FROM kecocokan
                 WHERE id_penawaran = %s
                 ORDER BY skor_relevansi DESC, jarak_km ASC
                """,
                (id_penawaran,),
            )
            return list(await cur.fetchall())

    async def daftar_untuk_pembeli(self, id_pembeli: str, batas: int = 50) -> list[dict]:
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                SELECT id_kecocokan, id_penawaran, id_permintaan, id_pembeli,
                       arah, jarak_km, skor_relevansi, alasan, waktu_dibuat
                  FROM kecocokan
                 WHERE id_pembeli = %s
                 ORDER BY waktu_dibuat DESC
                 LIMIT %s
                """,
                (id_pembeli, batas),
            )
            return list(await cur.fetchall())
