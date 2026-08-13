"""Build the open-data half of the buyer directory from OpenStreetMap.

WHAT THIS SOLVES
    The recommendation engine can name a venue type ("titip ke pasar induk",
    "jual ke pengolah pangan") even when no buyer is registered -- but it has
    no idea WHERE any of them are. This script fills that in for the venue
    types that are public facilities, using OpenStreetMap.

WHY OSM AND NOT GOOGLE MAPS
    OSM data is ODbL-licensed: free, commercial use allowed, and explicitly
    queryable through the Overpass API. Google Places forbids caching results
    into a derivative database, which is exactly what a directory is, and
    scraping the Maps UI breaks its terms outright. See config/README.md.

LICENCE OBLIGATIONS -- DO NOT STRIP THESE
    1. ATTRIBUTION. Anything displaying this data must credit
       "© OpenStreetMap contributors" and state the ODbL licence. The header
       written into the output file carries this; keep it, and surface it in
       the app wherever these entries appear.
    2. SHARE-ALIKE. Extracting OSM into our own file creates a Derivative
       Database under ODbL. That is why this script writes to its OWN file
       (`direktori_osm.yaml`) and never mixes with team- or farmer-contributed
       entries -- the OSMF "Collective Database" guideline. Keep the files
       separate so share-alike does not reach data that is ours.

WHAT IT DELIBERATELY DOES NOT COLLECT
    No phone numbers, no emails, no operator names. OSM carries almost none
    for this region anyway (5 of 172 named entries, none of them relevant),
    and a small business's "business number" in Indonesia is usually a
    personal number -- personal data under UU 27/2022 (PDP). Public facility
    name + location only. Contact details enter the directory through consent,
    never through a scraper.

USAGE
    python -m scripts.ingest_osm                     # default: Lembang, 40 km
    python -m scripts.ingest_osm --lat -7.2 --lon 112.7 --radius 30

    Overpass fair use is ~10,000 requests/day; this script makes ONE. Do not
    put it in a loop or a cron job -- rerun it when the region changes.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
import urllib.error
import urllib.request
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
KELUARAN = REPO_ROOT / "config" / "direktori_osm.yaml"

OVERPASS = "https://overpass-api.de/api/interpreter"
# Overpass asks every client to identify itself.
USER_AGENT = "TERRA-GEMASTIK2026/0.1 (buyer directory ingest; contact: tim TERRA)"

# Lembang -- matches the seeded demo cluster.
LAT_AWAL, LON_AWAL, RADIUS_AWAL = -6.8118, 107.6175, 40_000

# OSM tag -> TERRA jenis_usaha. Only tags whose meaning is unambiguous are
# listed; anything else is skipped rather than guessed, because a wrong
# business type sends a farmer to someone who cannot use their harvest.
PEMETAAN: dict[tuple[str, str], str] = {
    ("amenity", "marketplace"): "lainnya",       # pasar -- rule base TOM-K0 opsi 3
    ("shop", "wholesale"): "lainnya",
    ("shop", "greengrocer"): "lainnya",
    ("landuse", "farmyard"): "peternak",
    ("amenity", "animal_breeding"): "peternak",
    ("craft", "food"): "pengolah_pangan",
}

# Name keywords that override the tag mapping. "Rumah Kompos" is tagged
# shop=agrarian in this region, which on its own is too vague to map.
KATA_KUNCI: dict[str, str] = {
    "kompos": "produsen_kompos",
    "peternakan": "peternak",
    "ternak": "peternak",
}

# Things tagged as marketplaces that are not a route for off-grade harvest.
# Matched case-insensitively against the name. OSM's `amenity=marketplace`
# covers everything from a pasar induk to a souvenir stall, so this list is
# what keeps the directory from sending a farmer to a bookshop.
TOLAK = (
    # modern retail chains
    "alfamart", "indomaret", "alfamidi", "superindo", "yogya", "griya",
    "indogrosir", "modern market", "business centre", "business center",
    # markets that trade something other than produce
    "buku",          # Pasar Buku Palasari -- a book market
    "loak",          # flea market
    "besi",          # Toko Besi -- hardware
    "bazaar", "bazar", "souvenir", "car boot",
    # single-shop retail rather than a market that absorbs volume
    "toko ",
    # wildlife breeding, not a livestock operation that takes feed
    "penangkaran",
)

# `landuse=farmyard` is drawn around any farm plot, so the name is often just
# the owner ("Asep") or noise ("figs"). Require a livestock word before
# treating one as a lead -- a farmer should not be sent to a stranger's field.
KATA_TERNAK = ("ternak", "peternakan", "sapi", "ayam", "kambing", "domba", "farm")

PERMINTAAN = """
[out:json][timeout:90];
(
  nwr["amenity"="marketplace"](around:{r},{lat},{lon});
  nwr["shop"="wholesale"](around:{r},{lat},{lon});
  nwr["shop"="greengrocer"](around:{r},{lat},{lon});
  nwr["shop"="agrarian"](around:{r},{lat},{lon});
  nwr["landuse"="farmyard"](around:{r},{lat},{lon});
  nwr["amenity"="animal_breeding"](around:{r},{lat},{lon});
  nwr["craft"="food"](around:{r},{lat},{lon});
);
out center tags;
"""


def ambil(lat: float, lon: float, radius: int) -> list[dict[str, Any]]:
    kueri = PERMINTAAN.format(r=radius, lat=lat, lon=lon)
    permintaan = urllib.request.Request(
        OVERPASS,
        data=kueri.encode("utf-8"),
        headers={"User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(permintaan, timeout=120) as tanggapan:
            muatan = json.loads(tanggapan.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            raise SystemExit(
                "Overpass menolak: terlalu banyak permintaan (429). "
                "Tunggu beberapa menit lalu ulangi -- jangan dijalankan berulang."
            ) from exc
        raise SystemExit(f"Overpass gagal: HTTP {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise SystemExit(f"Tidak dapat menghubungi Overpass: {exc.reason}") from exc

    return muatan.get("elements", [])


def klasifikasikan(tag: dict[str, str]) -> str | None:
    """Decide the TERRA business type, or None if the entry is unusable."""
    nama = tag.get("name", "").strip()
    if not nama:
        return None  # an unnamed point is not a lead
    if any(k in nama.lower() for k in TOLAK):
        return None

    for kata, jenis in KATA_KUNCI.items():
        if kata in nama.lower():
            return jenis

    # A farm plot only counts as a lead when its name says it keeps animals.
    if tag.get("landuse") == "farmyard":
        if any(k in nama.lower() for k in KATA_TERNAK):
            return "peternak"
        return None

    for (kunci, nilai), jenis in PEMETAAN.items():
        if tag.get(kunci) == nilai:
            return jenis
    return None


def koordinat(el: dict[str, Any]) -> tuple[float, float] | None:
    if "lat" in el and "lon" in el:
        return float(el["lat"]), float(el["lon"])
    pusat = el.get("center")
    if pusat:
        return float(pusat["lat"]), float(pusat["lon"])
    return None


def kutip(teks: str) -> str:
    return '"' + teks.replace("\\", "\\\\").replace('"', '\\"') + '"'


def tulis(entri: list[dict[str, Any]], lat: float, lon: float, radius: int) -> None:
    baris: list[str] = [
        "# ===========================================================================",
        "# DIREKTORI PEMBELI -- BAGIAN DATA TERBUKA (OpenStreetMap)",
        "# ===========================================================================",
        "# BERKAS INI DIHASILKAN OTOMATIS. Jangan diedit dengan tangan --",
        "# perubahan akan hilang saat `python -m scripts.ingest_osm` dijalankan lagi.",
        "# Entri hasil kurasi tim atau kontribusi petani TIDAK boleh ditaruh di sini;",
        "# gunakan berkas direktori terpisah supaya kewajiban share-alike ODbL tidak",
        "# ikut mengenai data milik tim sendiri (panduan OSMF 'Collective Database').",
        "#",
        "# ---------------------------------------------------------------------------",
        "# SUMBER DAN LISENSI  --  WAJIB DITAMPILKAN, JANGAN DIHAPUS",
        "# ---------------------------------------------------------------------------",
        "#   Sumber : OpenStreetMap, diambil lewat Overpass API",
        "#   Lisensi: Open Database License (ODbL) 1.0",
        "#   Atribusi WAJIB di mana pun data ini ditampilkan:",
        "#       © OpenStreetMap contributors",
        "#   Keterangan lisensi: https://www.openstreetmap.org/copyright",
        "#",
        "# CATATAN AKURASI",
        "#   Data ini belum diverifikasi tim. Tidak ada nomor kontak yang diambil --",
        "#   OSM hampir tidak punya untuk wilayah ini, dan nomor usaha kecil di",
        "#   Indonesia umumnya nomor pribadi (data pribadi menurut UU 27/2022).",
        "#   Aplikasi menampilkan entri ini sebagai 'belum diverifikasi', tanpa kontak.",
        "# ===========================================================================",
        "",
        "versi: 1",
        "sumber: osm",
        "lisensi: ODbL-1.0",
        'atribusi: "© OpenStreetMap contributors"',
        f"# kueri: pusat {lat}, {lon} -- radius {radius / 1000:g} km",
        "",
        "entri:",
    ]

    for e in entri:
        baris += [
            f"  - id: {e['id']}",
            f"    nama: {kutip(e['nama'])}",
            f"    jenis_usaha: {e['jenis_usaha']}",
            f"    koordinat: {{latitude: {e['latitude']:.6f}, longitude: {e['longitude']:.6f}}}",
            f"    sumber: osm",
            f"    referensi_osm: {kutip(e['ref'])}",
            f"    status_verifikasi: dari_sumber_terbuka",
        ]

    KELUARAN.write_text("\n".join(baris) + "\n", encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser(description="Ambil calon pembeli dari OpenStreetMap.")
    p.add_argument("--lat", type=float, default=LAT_AWAL)
    p.add_argument("--lon", type=float, default=LON_AWAL)
    p.add_argument("--radius", type=int, default=RADIUS_AWAL, help="meter")
    args = p.parse_args()

    print(f"Meminta data OSM di sekitar {args.lat}, {args.lon} (radius {args.radius / 1000:g} km)...")
    elemen = ambil(args.lat, args.lon, args.radius)
    print(f"  {len(elemen)} elemen diterima.")

    entri: list[dict[str, Any]] = []
    terlihat: set[str] = set()
    for el in elemen:
        tag = el.get("tags", {})
        jenis = klasifikasikan(tag)
        if jenis is None:
            continue
        titik = koordinat(el)
        if titik is None:
            continue

        nama = tag["name"].strip()
        # The same market is often mapped as both a node and a way.
        kunci = f"{nama.lower()}|{titik[0]:.3f}|{titik[1]:.3f}"
        if kunci in terlihat:
            continue
        terlihat.add(kunci)

        entri.append(
            {
                "id": f"OSM-{el['type'][0].upper()}{el['id']}",
                "nama": nama,
                "jenis_usaha": jenis,
                "latitude": titik[0],
                "longitude": titik[1],
                "ref": f"{el['type']}/{el['id']}",
            }
        )

    entri.sort(key=lambda e: (e["jenis_usaha"], e["nama"].lower()))
    tulis(entri, args.lat, args.lon, args.radius)

    print(f"  {len(entri)} entri dapat dipakai -> {KELUARAN.relative_to(REPO_ROOT)}")
    per_jenis: dict[str, int] = {}
    for e in entri:
        per_jenis[e["jenis_usaha"]] = per_jenis.get(e["jenis_usaha"], 0) + 1
    for jenis, jumlah in sorted(per_jenis.items(), key=lambda x: -x[1]):
        print(f"    {jumlah:>4}  {jenis}")
    print()
    print("Ingat: tampilkan '© OpenStreetMap contributors' di mana pun data ini muncul.")


if __name__ == "__main__":
    sys.exit(main())
