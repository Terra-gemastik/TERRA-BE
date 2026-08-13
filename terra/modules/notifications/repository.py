"""SQL for `notifikasi`."""

from __future__ import annotations

from psycopg import AsyncConnection
from psycopg.types.json import Jsonb


class NotifikasiRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self._conn = conn

    async def simpan_banyak(self, baris: list[dict]) -> None:
        """Persist several notifications in one statement.

        Same reasoning as `KecocokanRepository.simpan_banyak`: these are
        written inside `POST /penawaran`, where every extra round trip counts
        against the platform's function timeout.
        """
        if not baris:
            return

        nilai: list = []
        petak: list[str] = []
        for b in baris:
            petak.append("(%s, %s, %s, %s, %s, %s, %s, %s)")
            nilai.extend(
                [
                    b["id_notifikasi"],
                    b["id_penerima"],
                    b["jenis"],
                    b["judul"],
                    b["isi"],
                    Jsonb(b["data"]),
                    b["mendesak"],
                    b["status_kirim"],
                ]
            )

        async with self._conn.cursor() as cur:
            await cur.execute(
                f"""
                INSERT INTO notifikasi (id_notifikasi, id_penerima, jenis, judul,
                                        isi, data, mendesak, status_kirim)
                VALUES {", ".join(petak)}
                """,
                nilai,
            )

    async def simpan(
        self,
        *,
        id_notifikasi: str,
        id_penerima: str,
        jenis: str,
        judul: str,
        isi: str,
        data: dict,
        mendesak: bool,
        status_kirim: str,
    ) -> None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO notifikasi (id_notifikasi, id_penerima, jenis, judul,
                                        isi, data, mendesak, status_kirim)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    id_notifikasi,
                    id_penerima,
                    jenis,
                    judul,
                    isi,
                    Jsonb(data),
                    mendesak,
                    status_kirim,
                ),
            )

    async def daftar(self, id_penerima: str, batas: int = 50) -> list[dict]:
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                SELECT id_notifikasi, id_penerima, jenis, judul, isi, data,
                       mendesak, status_kirim, waktu_dibuat, waktu_dibaca
                  FROM notifikasi
                 WHERE id_penerima = %s
                 ORDER BY mendesak DESC, waktu_dibuat DESC
                 LIMIT %s
                """,
                (id_penerima, batas),
            )
            return list(await cur.fetchall())

    async def tandai_dibaca(self, id_notifikasi: str, id_penerima: str) -> bool:
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                UPDATE notifikasi SET waktu_dibaca = now()
                 WHERE id_notifikasi = %s AND id_penerima = %s
                RETURNING id_notifikasi
                """,
                (id_notifikasi, id_penerima),
            )
            return await cur.fetchone() is not None
