"""SQL for `pos_komunitas`."""

from __future__ import annotations

from psycopg import AsyncConnection


class KomunitasRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self._conn = conn

    async def simpan_pos(
        self, *, id_pos: str, id_penulis: str, wilayah: str, isi: str
    ) -> None:
        async with self._conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO pos_komunitas (id_pos, id_penulis, wilayah, isi)
                VALUES (%s, %s, %s, %s)
                """,
                (id_pos, id_penulis, wilayah, isi),
            )

    async def daftar_pos(self, wilayah: str | None = None, batas: int = 30) -> list[dict]:
        sql = """
            SELECT p.id_pos, p.id_penulis, p.wilayah, p.isi, p.waktu_dibuat,
                   u.nama AS nama_penulis
              FROM pos_komunitas p
              LEFT JOIN pengguna u ON u.id_pengguna = p.id_penulis
        """
        params: tuple = ()
        if wilayah:
            sql += " WHERE p.wilayah ILIKE %s"
            params = (f"%{wilayah}%",)
        sql += " ORDER BY p.waktu_dibuat DESC LIMIT %s"
        params = params + (batas,)

        async with self._conn.cursor() as cur:
            await cur.execute(sql, params)
            return list(await cur.fetchall())
