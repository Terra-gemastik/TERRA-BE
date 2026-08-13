"""Database initialization CLI.

Applies `terra/db/schema.sql` (idempotent -- `CREATE TABLE IF NOT EXISTS`
throughout, safe to run repeatedly) and, with `--seed`, loads the demo
dataset from `terra/db/seed.py` on top of it.

    python -m scripts.init_db            # schema only
    python -m scripts.init_db --seed     # schema + demo data

`--seed` wipes existing rows first (`terra.db.seed.jalankan(..., bersihkan=True)`
truncates all 13 tables) before reinserting the demo dataset -- see that
module's docstring for why (reputation is recomputed through the real
service, not hand-written).

Connects using the same `DATABASE_URL` / `POSTGRES_URL_NON_POOLING`
resolution as the running app (`terra.core.config.Settings.db_url`), so
pointing this at a different database is a `.env` / environment-variable
change, not a code change.
"""

from __future__ import annotations

import argparse
import asyncio
import pathlib
import sys

from terra.core.db import koneksi

if sys.platform == "win32":
    # psycopg's async mode needs a selector event loop; Windows defaults to
    # the Proactor loop. Vercel runs Linux, so this only matters here.
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

SCHEMA_PATH = pathlib.Path(__file__).resolve().parent.parent / "terra" / "db" / "schema.sql"


def _pisahkan_pernyataan(teks_sql: str) -> list[str]:
    """Split the schema file into individual statements.

    psycopg3's `execute()` only accepts one statement at a time. The schema
    has no functions/triggers (no dollar-quoted bodies), so splitting on
    top-level semicolons is safe.
    """
    return [pernyataan.strip() for pernyataan in teks_sql.split(";") if pernyataan.strip()]


async def _terapkan_skema(conn) -> int:
    teks_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    pernyataan = _pisahkan_pernyataan(teks_sql)
    async with conn.cursor() as cur:
        for stmt in pernyataan:
            await cur.execute(stmt)
    return len(pernyataan)


async def jalankan(seed: bool) -> None:
    async with koneksi() as conn:
        jumlah = await _terapkan_skema(conn)
        print(f"Skema diterapkan ({jumlah} pernyataan, idempotent).")

        if seed:
            from terra.db import seed as seed_module

            ringkasan = await seed_module.jalankan(conn, bersihkan=True)
            print("Data demo dimuat:")
            for kunci, nilai in ringkasan.items():
                print(f"  {kunci}: {nilai}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Inisialisasi basis data TERRA.")
    parser.add_argument(
        "--seed",
        action="store_true",
        help="Muat juga data demo (menimpa/mengosongkan data yang ada terlebih dahulu).",
    )
    args = parser.parse_args()
    asyncio.run(jalankan(args.seed))


if __name__ == "__main__":
    main()
