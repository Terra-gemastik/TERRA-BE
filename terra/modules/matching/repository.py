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
