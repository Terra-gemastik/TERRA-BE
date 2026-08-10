"""SQL for `pengguna`, `profil_petani`, `profil_pembeli`."""

from __future__ import annotations

from typing import Any

from psycopg import AsyncConnection

from terra.core.domain import (
    JenisUsaha,
    Komoditas,
    Koordinat,
    Peran,
    RingkasanPengguna,
)


def _ke_ringkasan(baris: dict[str, Any]) -> RingkasanPengguna:
    return RingkasanPengguna(
        id_pengguna=baris["id_pengguna"],
        nama=baris["nama"],
        peran=Peran(baris["peran"]),
        koordinat=Koordinat(latitude=baris["latitude"], longitude=baris["longitude"]),
        alamat_umum=baris.get("alamat_umum"),
        nomor_whatsapp=baris.get("nomor_whatsapp"),
        jenis_usaha=JenisUsaha(baris["jenis_usaha"]) if baris.get("jenis_usaha") else None,
        nama_usaha=baris.get("nama_usaha"),
        komoditas_utama=[Komoditas(k) for k in (baris.get("komoditas_utama") or [])],
    )


_PILIH = """
    SELECT p.id_pengguna, p.nama, p.peran, p.nomor_whatsapp,
           p.latitude, p.longitude, p.alamat_umum,
           pt.komoditas_utama,
           pb.jenis_usaha, pb.nama_usaha
      FROM pengguna p
      LEFT JOIN profil_petani  pt ON pt.id_pengguna = p.id_pengguna
      LEFT JOIN profil_pembeli pb ON pb.id_pengguna = p.id_pengguna
"""


class PenggunaRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self._conn = conn

    async def buat_pengguna(
        self,
        *,
        id_pengguna: str,
        nama: str,
        peran: Peran,
        latitude: float,
        longitude: float,
        alamat_umum: str | None,
        nomor_whatsapp: str | None,
        token_akses: str,
    ) -> None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO pengguna (id_pengguna, nama, peran, nomor_whatsapp,
                                      token_akses, latitude, longitude, alamat_umum)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    id_pengguna,
                    nama,
                    peran.value,
                    nomor_whatsapp,
                    token_akses,
                    latitude,
                    longitude,
                    alamat_umum,
                ),
            )

    async def buat_profil_petani(
        self, id_pengguna: str, komoditas_utama: list[Komoditas]
    ) -> None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO profil_petani (id_pengguna, komoditas_utama)
                VALUES (%s, %s)
                ON CONFLICT (id_pengguna) DO UPDATE SET komoditas_utama = EXCLUDED.komoditas_utama
                """,
                (id_pengguna, [k.value for k in komoditas_utama]),
            )

    async def buat_profil_pembeli(
        self, id_pengguna: str, jenis_usaha: JenisUsaha, nama_usaha: str | None
    ) -> None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO profil_pembeli (id_pengguna, jenis_usaha, nama_usaha)
                VALUES (%s, %s, %s)
                ON CONFLICT (id_pengguna) DO UPDATE
                    SET jenis_usaha = EXCLUDED.jenis_usaha,
                        nama_usaha  = EXCLUDED.nama_usaha
                """,
                (id_pengguna, jenis_usaha.value, nama_usaha),
            )

    async def ambil(self, id_pengguna: str) -> RingkasanPengguna | None:
        async with self._conn.cursor() as cur:
            await cur.execute(_PILIH + " WHERE p.id_pengguna = %s", (id_pengguna,))
            baris = await cur.fetchone()
        return _ke_ringkasan(baris) if baris else None

    async def ambil_banyak(self, ids: list[str]) -> dict[str, RingkasanPengguna]:
        if not ids:
            return {}
        async with self._conn.cursor() as cur:
            await cur.execute(_PILIH + " WHERE p.id_pengguna = ANY(%s)", (ids,))
            baris_semua = await cur.fetchall()
        return {b["id_pengguna"]: _ke_ringkasan(b) for b in baris_semua}

    async def perbarui_lokasi(
        self, id_pengguna: str, latitude: float, longitude: float, alamat_umum: str | None
    ) -> None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                UPDATE pengguna
                   SET latitude = %s, longitude = %s,
                       alamat_umum = COALESCE(%s, alamat_umum)
                 WHERE id_pengguna = %s
                """,
                (latitude, longitude, alamat_umum, id_pengguna),
            )

    async def daftar(self, peran: Peran | None = None) -> list[RingkasanPengguna]:
        sql = _PILIH
        params: tuple = ()
        if peran is not None:
            sql += " WHERE p.peran = %s"
            params = (peran.value,)
        sql += " ORDER BY p.waktu_dibuat"
        async with self._conn.cursor() as cur:
            await cur.execute(sql, params)
            baris_semua = await cur.fetchall()
        return [_ke_ringkasan(b) for b in baris_semua]
