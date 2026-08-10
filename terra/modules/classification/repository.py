"""SQL for `klasifikasi`."""

from __future__ import annotations

from typing import Any

from psycopg import AsyncConnection
from psycopg.types.json import Jsonb

from terra.core.domain import (
    Citra,
    KondisiKode,
    Komoditas,
    MetodeKlasifikasi,
    Pemicu,
    RingkasanKlasifikasi,
    TingkatKeparahan,
)


def _ke_ringkasan(baris: dict[str, Any]) -> RingkasanKlasifikasi:
    return RingkasanKlasifikasi(
        id_klasifikasi=baris["id_klasifikasi"],
        komoditas=Komoditas(baris["komoditas"]),
        pemicu=Pemicu(baris["pemicu"]),
        jenis_kondisi=[KondisiKode(k) for k in baris["jenis_kondisi"]],
        tingkat_keparahan=TingkatKeparahan(baris["tingkat_keparahan"]),
        skor_keyakinan=baris["skor_keyakinan"],
        metode_klasifikasi=MetodeKlasifikasi(baris["metode_klasifikasi"]),
        label_bahasa=baris["label_bahasa"],
        butuh_konfirmasi_manual=baris["butuh_konfirmasi_manual"],
        citra=[Citra(**c) for c in (baris["citra"] or [])],
    )


class KlasifikasiRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self._conn = conn

    async def simpan(
        self,
        *,
        id_klasifikasi: str,
        id_petani: str,
        komoditas: Komoditas,
        pemicu: Pemicu,
        jenis_kondisi: list[KondisiKode],
        tingkat_keparahan: TingkatKeparahan,
        skor_keyakinan: float | None,
        metode_klasifikasi: MetodeKlasifikasi,
        label_bahasa: str,
        butuh_konfirmasi_manual: bool,
        deteksi: list[dict],
        citra: list[Citra],
        geotag_mencurigakan: bool,
        sumber_placeholder: bool,
    ) -> None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO klasifikasi (
                    id_klasifikasi, id_petani, komoditas, pemicu, jenis_kondisi,
                    tingkat_keparahan, skor_keyakinan, metode_klasifikasi,
                    label_bahasa, butuh_konfirmasi_manual, deteksi, citra,
                    geotag_mencurigakan, sumber_placeholder
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    id_klasifikasi,
                    id_petani,
                    komoditas.value,
                    pemicu.value,
                    [k.value for k in jenis_kondisi],
                    tingkat_keparahan.value,
                    skor_keyakinan,
                    metode_klasifikasi.value,
                    label_bahasa,
                    butuh_konfirmasi_manual,
                    Jsonb(deteksi),
                    Jsonb([c.model_dump() for c in citra]),
                    geotag_mencurigakan,
                    sumber_placeholder,
                ),
            )

    async def ambil(self, id_klasifikasi: str) -> RingkasanKlasifikasi | None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                SELECT id_klasifikasi, komoditas, pemicu, jenis_kondisi,
                       tingkat_keparahan, skor_keyakinan, metode_klasifikasi,
                       label_bahasa, butuh_konfirmasi_manual, citra
                  FROM klasifikasi
                 WHERE id_klasifikasi = %s
                """,
                (id_klasifikasi,),
            )
            baris = await cur.fetchone()
        return _ke_ringkasan(baris) if baris else None

    async def id_petani(self, id_klasifikasi: str) -> str | None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                "SELECT id_petani FROM klasifikasi WHERE id_klasifikasi = %s",
                (id_klasifikasi,),
            )
            baris = await cur.fetchone()
        return baris["id_petani"] if baris else None
