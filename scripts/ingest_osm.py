"""Pre-warm the venue directory for a region.

Venues are normally fetched on demand: the first time anyone asks about an
area, `matching/osm.py` looks it up on OpenStreetMap and stores it. That works
everywhere, but the farmer who happens to be first pays a 6-14 second wait.

This script does that lookup ahead of time, so a region you know will be used
-- a demo location, a pilot area -- is already warm.

    python -m scripts.ingest_osm                        # Lembang, 50 km
    python -m scripts.ingest_osm --lat -7.2575 --lon 112.7521 --radius 40

It writes to the SAME tables the app reads (`tempat_penyaluran`,
`wilayah_terindeks`), so a pre-warmed area is indistinguishable from one
filled by a farmer opening the screen. Re-running is safe: places are keyed on
their OpenStreetMap reference and refresh rather than duplicate.

LICENCE
    OpenStreetMap under ODbL. Attribution is mandatory wherever these rows are
    displayed; the API returns it with every response. No contact details are
    collected -- see `terra/modules/matching/osm.py` for why.

    Overpass fair use is roughly 10,000 requests/day and one call per region is
    nowhere near it, but do not put this in a loop.
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from terra.core.db import koneksi
from terra.modules.matching import osm
from terra.modules.matching.repository import TempatRepository

if sys.platform == "win32":
    # psycopg's async mode needs a selector event loop; Windows defaults to
    # the Proactor loop. Vercel runs Linux, so this only matters here.
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

LAT_AWAL, LON_AWAL, RADIUS_AWAL = -6.8118, 107.6175, 50


async def jalankan(lat: float, lon: float, radius_km: int) -> int:
    print(f"Mencari tempat di sekitar {lat}, {lon} (radius {radius_km} km)…")
    ditemukan = await osm.cari_tempat(lat, lon, radius_km)

    if ditemukan is None:
        print("GAGAL: OpenStreetMap tidak terjangkau (timeout atau batas laju).")
        print("Wilayah TIDAK ditandai terindeks — aman untuk dicoba lagi nanti.")
        return 1

    print(f"  {len(ditemukan)} tempat dapat dipakai.")

    async with koneksi() as conn:
        repo = TempatRepository(conn)
        baru = await repo.simpan_banyak(ditemukan)
        await repo.catat_wilayah(
            id_wilayah=f"w_{lat:.2f}_{lon:.2f}_{radius_km}",
            lat=lat,
            lon=lon,
            radius_km=radius_km,
            jumlah=len(ditemukan),
        )

    print(f"  {baru} baru disimpan, sisanya sudah ada.")
    per_jenis: dict[str, int] = {}
    for t in ditemukan:
        per_jenis[t["jenis_usaha"]] = per_jenis.get(t["jenis_usaha"], 0) + 1
    for jenis, jumlah in sorted(per_jenis.items(), key=lambda x: -x[1]):
        print(f"    {jumlah:>4}  {jenis}")

    print()
    print("Ingat: tampilkan '© OpenStreetMap contributors' di mana pun data ini muncul.")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(
        description="Isi direktori tempat penyaluran untuk satu wilayah lebih awal."
    )
    p.add_argument("--lat", type=float, default=LAT_AWAL)
    p.add_argument("--lon", type=float, default=LON_AWAL)
    p.add_argument("--radius", type=int, default=RADIUS_AWAL, help="kilometer")
    args = p.parse_args()
    return asyncio.run(jalankan(args.lat, args.lon, args.radius))


if __name__ == "__main__":
    sys.exit(main())
