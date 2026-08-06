"""Create the schema and (optionally) load demo data.

    python -m scripts.init_db              # schema only
    python -m scripts.init_db --seed       # schema + demo data (wipes first)
    python -m scripts.init_db --seed-only  # demo data, leave schema alone

Runs against whatever `DATABASE_URL` points at -- a local Postgres by default,
Neon or any other provider by changing one line in `.env`. There is no
provider-specific code here or anywhere else.
"""

from __future__ import annotations

import argparse
import asyncio
import pathlib
import sys

_REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from terra.core.config import get_settings  # noqa: E402
from terra.core.db import koneksi  # noqa: E402
from terra.db import seed  # noqa: E402

JALUR_SKEMA = _REPO_ROOT / "terra" / "db" / "schema.sql"


async def buat_skema() -> None:
    sql = JALUR_SKEMA.read_text(encoding="utf-8")
    async with koneksi() as conn:
        async with conn.cursor() as cur:
            await cur.execute(sql)
    print(f"OK  skema diterapkan dari {JALUR_SKEMA.name}")


async def muat_seed() -> None:
    async with koneksi() as conn:
        ringkasan = await seed.jalankan(conn)
    print("OK  data demo dimuat:")
    for kunci, nilai in ringkasan.items():
        print(f"      {kunci:<20} {nilai}")
    print()
    print("    Token demo untuk tombol Authorize di /docs:")
    print("      petani  : demo-petani-1, demo-petani-2")
    print("      pembeli : demo-pembeli-1 … demo-pembeli-6")


async def utama(argumen: argparse.Namespace) -> int:
    pengaturan = get_settings()
    # Never print the password back at the user.
    aman = pengaturan.database_url.split("@")[-1]
    print(f"    basis data: …@{aman}")
    if pengaturan.is_pooled_connection:
        print("    terdeteksi koneksi terpooling -- prepared statement dimatikan")

    try:
        if not argumen.seed_only:
            await buat_skema()
        if argumen.seed or argumen.seed_only:
            await muat_seed()
    except Exception as exc:  # noqa: BLE001 -- top-level CLI reporting
        print(f"GAGAL: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Siapkan basis data TERRA.")
    parser.add_argument(
        "--seed", action="store_true", help="muat data demo setelah membuat skema"
    )
    parser.add_argument(
        "--seed-only",
        action="store_true",
        help="hanya muat data demo, jangan sentuh skema",
    )
    sys.exit(asyncio.run(utama(parser.parse_args())))
