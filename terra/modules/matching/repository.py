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


class TempatRepository:
    """Open-data venues, filled on demand from OpenStreetMap.

    Owned by `matching`. Rows carry no contact details by design -- see
    `osm.py` for why.
    """

    def __init__(self, conn) -> None:
        self._conn = conn

    async def wilayah_sudah_diindeks(
        self, lat: float, lon: float, radius_km: int
    ) -> bool:
        """Has an earlier fetch already covered this point?

        Uses a bounding box in SQL rather than exact Haversine: this only
        decides whether to spend a network call, so being slightly generous is
        the right trade. A point counts as covered when it falls inside a
        previously indexed circle.
        """
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                SELECT 1
                  FROM wilayah_terindeks
                 WHERE radius_km >= %s
                   AND abs(latitude  - %s) < (radius_km / 111.0)
                   AND abs(longitude - %s) < (radius_km / 111.0)
                 LIMIT 1
                """,
                (radius_km, lat, lon),
            )
            return await cur.fetchone() is not None

    async def catat_wilayah(
        self, *, id_wilayah: str, lat: float, lon: float, radius_km: int, jumlah: int
    ) -> None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO wilayah_terindeks
                       (id_wilayah, latitude, longitude, radius_km, jumlah_tempat)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (id_wilayah) DO UPDATE
                   SET jumlah_tempat = EXCLUDED.jumlah_tempat,
                       waktu_diindeks = now()
                """,
                (id_wilayah, lat, lon, radius_km, jumlah),
            )

    async def simpan_banyak(self, baris: list[dict]) -> int:
        """Insert freshly fetched venues in one statement.

        Keyed on the OpenStreetMap reference, so overlapping areas refresh a
        place rather than duplicating it.
        """
        if not baris:
            return 0

        nilai: list = []
        petak: list[str] = []
        for b in baris:
            petak.append("(%s, %s, %s, %s, %s, %s)")
            nilai.extend(
                [
                    b["id_tempat"], b["nama"], b["jenis_usaha"],
                    b["latitude"], b["longitude"], b["referensi_osm"],
                ]
            )

        async with self._conn.cursor() as cur:
            await cur.execute(
                f"""
                INSERT INTO tempat_penyaluran
                       (id_tempat, nama, jenis_usaha, latitude, longitude, referensi_osm)
                VALUES {", ".join(petak)}
                ON CONFLICT (referensi_osm) DO NOTHING
                """,
                nilai,
            )
            return cur.rowcount or 0

    async def sekitar(self, lat: float, lon: float, radius_km: int) -> list[dict]:
        """Venues near a point, nearest first.

        Distance is computed in SQL so only the rows that will be shown come
        back. A bounding box narrows the scan before the trigonometry runs.
        """
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                SELECT id_tempat, nama, jenis_usaha, latitude, longitude,
                       status_verifikasi,
                       6371.0088 * 2 * asin(sqrt(
                           power(sin(radians(latitude - %s) / 2), 2)
                         + cos(radians(%s)) * cos(radians(latitude))
                         * power(sin(radians(longitude - %s) / 2), 2)
                       )) AS jarak_km
                  FROM tempat_penyaluran
                 WHERE abs(latitude  - %s) < (%s / 111.0)
                   AND abs(longitude - %s) < (%s / 111.0)
                 ORDER BY jarak_km
                 LIMIT 200
                """,
                (lat, lat, lon, lat, radius_km, lon, radius_km),
            )
            baris = await cur.fetchall()
        return [b for b in baris if b["jarak_km"] is not None and b["jarak_km"] <= radius_km]
