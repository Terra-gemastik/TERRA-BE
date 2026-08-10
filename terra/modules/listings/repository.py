"""SQL for `penawaran_petani` and `permintaan_pembeli`."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from psycopg import AsyncConnection
from psycopg.types.json import Jsonb

from terra.core.domain import (
    Citra,
    JenisUsaha,
    KondisiKode,
    KondisiPenyimpanan,
    Komoditas,
    Koordinat,
    MetodeKlasifikasi,
    Pemicu,
    RentangHarga,
    RingkasanPenawaran,
    RingkasanPermintaan,
    StatusPenawaran,
    StatusPermintaan,
    TingkatKeparahan,
)


def _ke_penawaran(baris: dict[str, Any]) -> RingkasanPenawaran:
    return RingkasanPenawaran(
        id_penawaran=baris["id_penawaran"],
        id_petani=baris["id_petani"],
        pemicu=Pemicu(baris["pemicu"]),
        komoditas=Komoditas(baris["komoditas"]),
        jenis_kondisi=[KondisiKode(k) for k in baris["jenis_kondisi"]],
        tingkat_keparahan=TingkatKeparahan(baris["tingkat_keparahan"]),
        metode_klasifikasi=MetodeKlasifikasi(baris["metode_klasifikasi"]),
        skor_keyakinan=baris["skor_keyakinan"],
        volume=baris["volume"],
        lama_sejak_panen=baris["lama_sejak_panen"],
        kondisi_penyimpanan=(
            KondisiPenyimpanan(baris["kondisi_penyimpanan"])
            if baris["kondisi_penyimpanan"]
            else None
        ),
        sisa_jendela_hari=baris["sisa_jendela_hari"],
        mendesak=baris["mendesak"],
        koordinat=Koordinat(latitude=baris["latitude"], longitude=baris["longitude"]),
        status=StatusPenawaran(baris["status"]),
        citra=[Citra(**c) for c in (baris["citra"] or [])],
    )


def _ke_permintaan(baris: dict[str, Any]) -> RingkasanPermintaan:
    return RingkasanPermintaan(
        id_permintaan=baris["id_permintaan"],
        id_pembeli=baris["id_pembeli"],
        jenis_usaha=JenisUsaha(baris["jenis_usaha"]),
        komoditas_dicari=[Komoditas(k) for k in baris["komoditas_dicari"]],
        kondisi_diterima=[KondisiKode(k) for k in baris["kondisi_diterima"]],
        keparahan_maksimal=TingkatKeparahan(baris["keparahan_maksimal"]),
        volume_minimum=baris["volume_minimum"],
        volume_dibutuhkan=baris["volume_dibutuhkan"],
        radius_maksimal=baris["radius_maksimal"],
        rentang_harga=RentangHarga(min=baris["harga_min"], max=baris["harga_max"]),
        koordinat=Koordinat(latitude=baris["latitude"], longitude=baris["longitude"]),
        status=StatusPermintaan(baris["status"]),
    )


_KOLOM_PENAWARAN = """
    id_penawaran, id_petani, pemicu, komoditas, citra, jenis_kondisi,
    tingkat_keparahan, skor_keyakinan, metode_klasifikasi, volume,
    lama_sejak_panen, kondisi_penyimpanan, sisa_jendela_hari, mendesak,
    latitude, longitude, status
"""

_KOLOM_PERMINTAAN = """
    id_permintaan, id_pembeli, jenis_usaha, komoditas_dicari, kondisi_diterima,
    keparahan_maksimal, volume_minimum, volume_dibutuhkan, radius_maksimal,
    harga_min, harga_max, latitude, longitude, status
"""


class ListingsRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self._conn = conn

    # -- penawaran ---------------------------------------------------------
    async def simpan_penawaran(
        self,
        *,
        id_penawaran: str,
        id_petani: str,
        id_klasifikasi: str | None,
        pemicu: Pemicu,
        komoditas: Komoditas,
        citra: list[Citra],
        jenis_kondisi: list[KondisiKode],
        tingkat_keparahan: TingkatKeparahan,
        skor_keyakinan: float | None,
        metode_klasifikasi: MetodeKlasifikasi,
        volume: float,
        lama_sejak_panen: int | None,
        kondisi_penyimpanan: KondisiPenyimpanan | None,
        sisa_jendela_hari: int | None,
        mendesak: bool,
        koordinat: Koordinat,
    ) -> None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO penawaran_petani (
                    id_penawaran, id_petani, id_klasifikasi, pemicu, komoditas,
                    citra, jenis_kondisi, tingkat_keparahan, skor_keyakinan,
                    metode_klasifikasi, volume, lama_sejak_panen,
                    kondisi_penyimpanan, sisa_jendela_hari, mendesak,
                    latitude, longitude
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    id_penawaran,
                    id_petani,
                    id_klasifikasi,
                    pemicu.value,
                    komoditas.value,
                    Jsonb([c.model_dump() for c in citra]),
                    [k.value for k in jenis_kondisi],
                    tingkat_keparahan.value,
                    skor_keyakinan,
                    metode_klasifikasi.value,
                    volume,
                    lama_sejak_panen,
                    kondisi_penyimpanan.value if kondisi_penyimpanan else None,
                    sisa_jendela_hari,
                    mendesak,
                    koordinat.latitude,
                    koordinat.longitude,
                ),
            )

    async def ambil_penawaran(self, id_penawaran: str) -> RingkasanPenawaran | None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                f"SELECT {_KOLOM_PENAWARAN} FROM penawaran_petani WHERE id_penawaran = %s",
                (id_penawaran,),
            )
            baris = await cur.fetchone()
        return _ke_penawaran(baris) if baris else None

    async def daftar_penawaran(
        self,
        *,
        id_petani: str | None = None,
        status: StatusPenawaran | None = None,
        komoditas: Komoditas | None = None,
        batas: int = 50,
    ) -> list[RingkasanPenawaran]:
        klausa: list[str] = []
        params: list[Any] = []
        if id_petani:
            klausa.append("id_petani = %s")
            params.append(id_petani)
        if status:
            klausa.append("status = %s")
            params.append(status.value)
        if komoditas:
            klausa.append("komoditas = %s")
            params.append(komoditas.value)

        sql = f"SELECT {_KOLOM_PENAWARAN} FROM penawaran_petani"
        if klausa:
            sql += " WHERE " + " AND ".join(klausa)
        sql += " ORDER BY mendesak DESC, waktu_dibuat DESC LIMIT %s"
        params.append(batas)

        async with self._conn.cursor() as cur:
            await cur.execute(sql, tuple(params))
            baris_semua = await cur.fetchall()
        return [_ke_penawaran(b) for b in baris_semua]

    async def ubah_status_penawaran(
        self, id_penawaran: str, status: StatusPenawaran
    ) -> None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                "UPDATE penawaran_petani SET status = %s WHERE id_penawaran = %s",
                (status.value, id_penawaran),
            )

    # -- permintaan --------------------------------------------------------
    async def simpan_permintaan(
        self,
        *,
        id_permintaan: str,
        id_pembeli: str,
        jenis_usaha: JenisUsaha,
        komoditas_dicari: list[Komoditas],
        kondisi_diterima: list[KondisiKode],
        keparahan_maksimal: TingkatKeparahan,
        volume_minimum: float,
        volume_dibutuhkan: float,
        radius_maksimal: int,
        rentang_harga: RentangHarga,
        koordinat: Koordinat,
        waktu_kedaluwarsa: datetime | None,
    ) -> None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO permintaan_pembeli (
                    id_permintaan, id_pembeli, jenis_usaha, komoditas_dicari,
                    kondisi_diterima, keparahan_maksimal, volume_minimum,
                    volume_dibutuhkan, radius_maksimal, harga_min, harga_max,
                    latitude, longitude, waktu_kedaluwarsa
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    id_permintaan,
                    id_pembeli,
                    jenis_usaha.value,
                    [k.value for k in komoditas_dicari],
                    [k.value for k in kondisi_diterima],
                    keparahan_maksimal.value,
                    volume_minimum,
                    volume_dibutuhkan,
                    radius_maksimal,
                    rentang_harga.min,
                    rentang_harga.max,
                    koordinat.latitude,
                    koordinat.longitude,
                    waktu_kedaluwarsa,
                ),
            )

    async def ambil_permintaan(self, id_permintaan: str) -> RingkasanPermintaan | None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                f"SELECT {_KOLOM_PERMINTAAN} FROM permintaan_pembeli WHERE id_permintaan = %s",
                (id_permintaan,),
            )
            baris = await cur.fetchone()
        return _ke_permintaan(baris) if baris else None

    async def daftar_permintaan_aktif(
        self, komoditas: Komoditas | None = None
    ) -> list[RingkasanPermintaan]:
        """Active demands, with expiry applied at read time (PRD E-04).

        Evaluating expiry on read rather than via a scheduled job keeps this
        working on serverless, where there is no always-on process to run a
        sweeper.
        """
        sql = f"""
            SELECT {_KOLOM_PERMINTAAN}
              FROM permintaan_pembeli
             WHERE status = 'aktif'
               AND (waktu_kedaluwarsa IS NULL OR waktu_kedaluwarsa > now())
        """
        params: tuple = ()
        if komoditas is not None:
            sql += " AND %s = ANY(komoditas_dicari)"
            params = (komoditas.value,)
        sql += " ORDER BY waktu_dibuat DESC"

        async with self._conn.cursor() as cur:
            await cur.execute(sql, params)
            baris_semua = await cur.fetchall()
        return [_ke_permintaan(b) for b in baris_semua]

    async def daftar_permintaan_pembeli(
        self, id_pembeli: str
    ) -> list[RingkasanPermintaan]:
        async with self._conn.cursor() as cur:
            await cur.execute(
                f"""
                SELECT {_KOLOM_PERMINTAAN} FROM permintaan_pembeli
                 WHERE id_pembeli = %s ORDER BY waktu_dibuat DESC
                """,
                (id_pembeli,),
            )
            baris_semua = await cur.fetchall()
        return [_ke_permintaan(b) for b in baris_semua]

    async def ubah_status_permintaan(
        self, id_permintaan: str, status: StatusPermintaan
    ) -> None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                "UPDATE permintaan_pembeli SET status = %s WHERE id_permintaan = %s",
                (status.value, id_permintaan),
            )
