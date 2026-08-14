"""SQL for `transaksi`, `laporan_ketidaksesuaian` and `reputasi`."""

from __future__ import annotations

from typing import Any

from psycopg import AsyncConnection
from psycopg.types.json import Jsonb

from terra.core.domain import (
    Komoditas,
    KondisiKode,
    Peran,
    RingkasanReputasi,
    RingkasanTransaksi,
    StatusLaporan,
    StatusTransaksi,
)

from .reputasi import HitunganMentah


def _ke_transaksi(baris: dict[str, Any]) -> RingkasanTransaksi:
    selesai = baris.get("waktu_selesai")
    return RingkasanTransaksi(
        id_transaksi=baris["id_transaksi"],
        id_penawaran=baris["id_penawaran"],
        id_petani=baris["id_petani"],
        id_pembeli=baris["id_pembeli"],
        komoditas=Komoditas(baris["komoditas"]),
        volume=baris["volume"],
        nilai_total=baris["nilai_total"],
        status=StatusTransaksi(baris["status"]),
        waktu_selesai=selesai.isoformat() if selesai else None,
    )


_KOLOM_TRANSAKSI = """
    id_transaksi, id_penawaran, id_petani, id_pembeli, komoditas, volume,
    nilai_total, status, waktu_selesai
"""


class TrustRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self._conn = conn

    # -- transaksi ---------------------------------------------------------
    async def buat_transaksi(
        self,
        *,
        id_transaksi: str,
        id_penawaran: str | None,
        id_petani: str,
        id_pembeli: str,
        komoditas: Komoditas,
        volume: float,
        nilai_total: float,
    ) -> None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO transaksi (id_transaksi, id_penawaran, id_petani,
                                       id_pembeli, komoditas, volume, nilai_total, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'disepakati')
                """,
                (
                    id_transaksi,
                    id_penawaran,
                    id_petani,
                    id_pembeli,
                    komoditas.value,
                    volume,
                    nilai_total,
                ),
            )

    async def ambil_transaksi(self, id_transaksi: str) -> RingkasanTransaksi | None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                f"SELECT {_KOLOM_TRANSAKSI} FROM transaksi WHERE id_transaksi = %s",
                (id_transaksi,),
            )
            baris = await cur.fetchone()
        return _ke_transaksi(baris) if baris else None

    async def selesaikan_transaksi(
        self,
        *,
        id_transaksi: str,
        rating_untuk_petani: int | None,
        rating_untuk_pembeli: int | None,
        nilai_total: float | None,
    ) -> None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                UPDATE transaksi
                   SET status = 'selesai',
                       waktu_selesai = now(),
                       rating_untuk_petani  = COALESCE(%s, rating_untuk_petani),
                       rating_untuk_pembeli = COALESCE(%s, rating_untuk_pembeli),
                       nilai_total = COALESCE(%s, nilai_total)
                 WHERE id_transaksi = %s
                """,
                (rating_untuk_petani, rating_untuk_pembeli, nilai_total, id_transaksi),
            )

    async def batalkan_transaksi(self, id_transaksi: str, status: StatusTransaksi) -> None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                "UPDATE transaksi SET status = %s WHERE id_transaksi = %s",
                (status.value, id_transaksi),
            )

    async def daftar_transaksi(self, id_pengguna: str) -> list[RingkasanTransaksi]:
        async with self._conn.cursor() as cur:
            await cur.execute(
                f"""
                SELECT {_KOLOM_TRANSAKSI} FROM transaksi
                 WHERE id_petani = %s OR id_pembeli = %s
                 ORDER BY waktu_dibuat DESC
                """,
                (id_pengguna, id_pengguna),
            )
            return [_ke_transaksi(b) for b in await cur.fetchall()]

    # -- laporan ketidaksesuaian ------------------------------------------
    async def buat_laporan(
        self,
        *,
        id_laporan: str,
        id_transaksi: str,
        id_pelapor: str,
        id_terlapor: str,
        kondisi_diklaim: list[KondisiKode],
        kondisi_ditemukan: list[KondisiKode],
        catatan: str | None,
        foto_pembanding: list[dict],
    ) -> None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO laporan_ketidaksesuaian (
                    id_laporan, id_transaksi, id_pelapor, id_terlapor,
                    kondisi_diklaim, kondisi_ditemukan, catatan, foto_pembanding
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    id_laporan,
                    id_transaksi,
                    id_pelapor,
                    id_terlapor,
                    [k.value for k in kondisi_diklaim],
                    [k.value for k in kondisi_ditemukan],
                    catatan,
                    Jsonb(foto_pembanding),
                ),
            )

    async def ambil_laporan(self, id_laporan: str) -> dict | None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                SELECT id_laporan, id_transaksi, id_pelapor, id_terlapor,
                       kondisi_diklaim, kondisi_ditemukan, catatan,
                       foto_pembanding, status, waktu_dibuat
                  FROM laporan_ketidaksesuaian
                 WHERE id_laporan = %s
                """,
                (id_laporan,),
            )
            return await cur.fetchone()

    async def daftar_laporan(self, id_terlapor: str) -> list[dict]:
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                SELECT id_laporan, id_transaksi, id_pelapor, id_terlapor,
                       kondisi_diklaim, kondisi_ditemukan, catatan,
                       foto_pembanding, status, waktu_dibuat
                  FROM laporan_ketidaksesuaian
                 WHERE id_terlapor = %s
                 ORDER BY waktu_dibuat DESC
                """,
                (id_terlapor,),
            )
            return list(await cur.fetchall())

    async def ubah_status_laporan(
        self, id_laporan: str, status: StatusLaporan
    ) -> None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                "UPDATE laporan_ketidaksesuaian SET status = %s WHERE id_laporan = %s",
                (status.value, id_laporan),
            )

    # -- reputation --------------------------------------------------------
    async def hitungan_mentah(self, id_pengguna: str, peran: Peran) -> HitunganMentah:
        """Aggregate the event counts a reputation is derived from.

        One round trip; the arithmetic happens in `reputasi.py` where it can
        be read without SQL in the way.
        """
        kolom_sisi = "id_petani" if peran is Peran.petani else "id_pembeli"
        status_batal = (
            "dibatalkan_petani" if peran is Peran.petani else "dibatalkan_pembeli"
        )
        kolom_rating = (
            "rating_untuk_petani" if peran is Peran.petani else "rating_untuk_pembeli"
        )

        async with self._conn.cursor() as cur:
            await cur.execute(
                f"""
                SELECT
                    COUNT(*) FILTER (WHERE status = 'selesai')          AS selesai,
                    COUNT(*) FILTER (WHERE status = '{status_batal}')   AS dibatalkan,
                    COUNT({kolom_rating})                               AS jumlah_rating,
                    COALESCE(SUM({kolom_rating}), 0)                    AS total_rating
                  FROM transaksi
                 WHERE {kolom_sisi} = %s
                """,
                (id_pengguna,),
            )
            t = await cur.fetchone() or {}

            await cur.execute(
                """
                SELECT
                    COUNT(*) FILTER (WHERE status = 'terkonfirmasi') AS terkonfirmasi,
                    COUNT(*) FILTER (WHERE status = 'menunggu')      AS menunggu
                  FROM laporan_ketidaksesuaian
                 WHERE id_terlapor = %s
                """,
                (id_pengguna,),
            )
            l = await cur.fetchone() or {}

        return HitunganMentah(
            transaksi_selesai=t.get("selesai", 0) or 0,
            transaksi_dibatalkan_sendiri=t.get("dibatalkan", 0) or 0,
            laporan_terkonfirmasi=l.get("terkonfirmasi", 0) or 0,
            laporan_menunggu=l.get("menunggu", 0) or 0,
            jumlah_rating=t.get("jumlah_rating", 0) or 0,
            total_rating=float(t.get("total_rating", 0) or 0),
        )

    async def hitungan_mentah_banyak(
        self, peran_per_id: dict[str, Peran]
    ) -> dict[str, HitunganMentah]:
        """Aggregate reputation counts for many users in a fixed number of
        queries instead of one pair per user.

        WHY THIS EXISTS
            `ringkasan_banyak` used to loop over `hitungan_mentah`, costing two
            round trips per user. It is called by the forward-matching endpoint
            to show each candidate buyer's standing (D-05/F-07), so the cost
            scaled with the number of matches -- enough to push a plain READ
            past the platform's function timeout once a commodity had a dozen
            active demands.

            Three statements now, whatever the number of users: transactions
            keyed on the farmer side, transactions keyed on the buyer side, and
            reports. The arithmetic still happens in `reputasi.py`.
        """
        if not peran_per_id:
            return {}

        petani = [i for i, p in peran_per_id.items() if p is Peran.petani]
        pembeli = [i for i, p in peran_per_id.items() if p is Peran.pembeli]
        transaksi: dict[str, dict] = {}

        async with self._conn.cursor() as cur:
            for ids, kolom_sisi, status_batal, kolom_rating in (
                (petani, "id_petani", "dibatalkan_petani", "rating_untuk_petani"),
                (pembeli, "id_pembeli", "dibatalkan_pembeli", "rating_untuk_pembeli"),
            ):
                if not ids:
                    continue
                await cur.execute(
                    f"""
                    SELECT
                        {kolom_sisi} AS id_pengguna,
                        COUNT(*) FILTER (WHERE status = 'selesai')        AS selesai,
                        COUNT(*) FILTER (WHERE status = '{status_batal}') AS dibatalkan,
                        COUNT({kolom_rating})                             AS jumlah_rating,
                        COALESCE(SUM({kolom_rating}), 0)                  AS total_rating
                      FROM transaksi
                     WHERE {kolom_sisi} = ANY(%s)
                     GROUP BY {kolom_sisi}
                    """,
                    (ids,),
                )
                for baris in await cur.fetchall():
                    transaksi[baris["id_pengguna"]] = baris

            await cur.execute(
                """
                SELECT
                    id_terlapor AS id_pengguna,
                    COUNT(*) FILTER (WHERE status = 'terkonfirmasi') AS terkonfirmasi,
                    COUNT(*) FILTER (WHERE status = 'menunggu')      AS menunggu
                  FROM laporan_ketidaksesuaian
                 WHERE id_terlapor = ANY(%s)
                 GROUP BY id_terlapor
                """,
                (list(peran_per_id),),
            )
            laporan = {b["id_pengguna"]: b for b in await cur.fetchall()}

        hasil: dict[str, HitunganMentah] = {}
        for id_pengguna in peran_per_id:
            t = transaksi.get(id_pengguna, {})
            l = laporan.get(id_pengguna, {})
            hasil[id_pengguna] = HitunganMentah(
                transaksi_selesai=t.get("selesai", 0) or 0,
                transaksi_dibatalkan_sendiri=t.get("dibatalkan", 0) or 0,
                laporan_terkonfirmasi=l.get("terkonfirmasi", 0) or 0,
                laporan_menunggu=l.get("menunggu", 0) or 0,
                jumlah_rating=t.get("jumlah_rating", 0) or 0,
                total_rating=float(t.get("total_rating", 0) or 0),
            )
        return hasil

    async def simpan_reputasi(self, ringkasan: RingkasanReputasi) -> None:
        """Cache the derived reputation.

        `reputasi` is a materialised view of the event tables, refreshed
        whenever an event lands. Nothing reads it as authoritative -- it can
        always be rebuilt from `transaksi` + `laporan_ketidaksesuaian`.
        """
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO reputasi (id_pengguna, peran, jumlah_transaksi,
                                      skor_rata_rata, jumlah_laporan_ketidaksesuaian,
                                      jumlah_pembatalan_sepihak,
                                      tingkat_akurasi_deskripsi, waktu_diperbarui)
                VALUES (%s, %s, %s, %s, %s, %s, %s, now())
                ON CONFLICT (id_pengguna) DO UPDATE SET
                    peran                          = EXCLUDED.peran,
                    jumlah_transaksi               = EXCLUDED.jumlah_transaksi,
                    skor_rata_rata                 = EXCLUDED.skor_rata_rata,
                    jumlah_laporan_ketidaksesuaian = EXCLUDED.jumlah_laporan_ketidaksesuaian,
                    jumlah_pembatalan_sepihak      = EXCLUDED.jumlah_pembatalan_sepihak,
                    tingkat_akurasi_deskripsi      = EXCLUDED.tingkat_akurasi_deskripsi,
                    waktu_diperbarui               = now()
                """,
                (
                    ringkasan.id_pengguna,
                    ringkasan.peran.value,
                    ringkasan.jumlah_transaksi,
                    ringkasan.skor_rata_rata,
                    ringkasan.jumlah_laporan_ketidaksesuaian,
                    ringkasan.jumlah_pembatalan_sepihak,
                    ringkasan.tingkat_akurasi_deskripsi,
                ),
            )

    async def peran_tersimpan(self, id_pengguna: str) -> Peran | None:
        """Role from the users table -- read-only, and only as a fallback.

        Trust needs a role to compute the right side of the ledger. Asking
        onboarding is the normal path; this exists so the module still works
        when onboarding has been deleted.
        """
        async with self._conn.cursor() as cur:
            await cur.execute(
                "SELECT peran FROM pengguna WHERE id_pengguna = %s", (id_pengguna,)
            )
            baris = await cur.fetchone()
        return Peran(baris["peran"]) if baris else None
