"""OpenStreetMap lookup for nearby places to take harvest.

WHY THIS RUNS AT REQUEST TIME
    An earlier version shipped a file generated once for one region. Anyone
    outside it saw an empty screen -- a farmer in Surabaya got nothing, at any
    radius -- which quietly made "hyper-local matching" true only near the demo
    cluster. Fetching on demand covers every farmer, and each area is fetched
    once and then served from the database.

    The cost is one ~3s call the first time anybody asks about an area. That is
    acceptable here: this is a screen the farmer taps into deliberately, not
    part of PRD NF-01's 5s classification budget.

LICENCE -- ODbL, and it travels with the data
    Attribution ("© OpenStreetMap contributors") is mandatory wherever these
    rows are shown, which is why the API returns it in the payload rather than
    trusting a client to remember. Overpass fair use is roughly 10,000
    requests a day; one query per new area is nowhere near that, and the
    `wilayah_terindeks` table is what stops the same area being re-fetched.

WHAT IS DELIBERATELY NOT COLLECTED
    No phone numbers, emails or operator names. OSM has almost none for rural
    Indonesia, and a small business's "business number" there is usually a
    personal number -- personal data under UU 27/2022. Public-facility name and
    position only.
"""

from __future__ import annotations

import logging

import httpx

from terra.core.domain import JenisUsaha

logger = logging.getLogger(__name__)

OVERPASS = "https://overpass-api.de/api/interpreter"
USER_AGENT = "TERRA-GEMASTIK2026/0.1 (harvest routing; contact: tim TERRA)"

# Overpass latency is highly variable -- measured between 6s and 14s for the
# same 40 km query, and it rate-limits (429) under repeated use. This ceiling
# sits under `maxDuration` in vercel.json so a slow lookup gives up cleanly
# inside the request rather than being killed by the platform. Exceeding it
# degrades to "no venues yet", never to a failed request: the farmer still has
# their recommendations and any registered buyers.
BATAS_DETIK = 20.0

ATRIBUSI = "© OpenStreetMap contributors"
LISENSI = "ODbL-1.0"

# OSM tag -> TERRA business type. Only unambiguous tags are mapped; anything
# else is skipped rather than guessed, because a wrong type sends a farmer to
# someone who cannot use their harvest.
PEMETAAN: dict[tuple[str, str], JenisUsaha] = {
    ("amenity", "marketplace"): JenisUsaha.lainnya,
    ("shop", "wholesale"): JenisUsaha.lainnya,
    ("shop", "greengrocer"): JenisUsaha.lainnya,
    ("landuse", "farmyard"): JenisUsaha.peternak,
    ("amenity", "animal_breeding"): JenisUsaha.peternak,
    ("craft", "food"): JenisUsaha.pengolah_pangan,
}

# Name keywords that override the tag. "Rumah Kompos" is tagged shop=agrarian,
# which on its own is too vague to map.
KATA_KUNCI: dict[str, JenisUsaha] = {
    "kompos": JenisUsaha.produsen_kompos,
    "peternakan": JenisUsaha.peternak,
    "ternak": JenisUsaha.peternak,
}

# `amenity=marketplace` covers everything from a pasar induk to a souvenir
# stall. This list is what keeps the directory from sending a farmer to a
# bookshop.
TOLAK = (
    "alfamart", "indomaret", "alfamidi", "superindo", "yogya", "griya",
    "indogrosir", "modern market", "business centre", "business center",
    "buku", "loak", "besi", "bazaar", "bazar", "souvenir", "car boot",
    "toko ", "penangkaran",
)

# A farm plot's name is often just the owner ("Asep"). Require a livestock word
# before treating one as a lead -- nobody should be sent to a stranger's field.
KATA_TERNAK = ("ternak", "peternakan", "sapi", "ayam", "kambing", "domba", "farm")

_KUERI = """
[out:json][timeout:20];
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


def klasifikasikan(tag: dict) -> JenisUsaha | None:
    """Decide the business type, or None when the entry is not a usable lead."""
    nama = (tag.get("name") or "").strip()
    if not nama:
        return None  # an unnamed point is not somewhere a farmer can go
    rendah = nama.lower()
    if any(k in rendah for k in TOLAK):
        return None

    for kata, jenis in KATA_KUNCI.items():
        if kata in rendah:
            return jenis

    if tag.get("landuse") == "farmyard":
        return JenisUsaha.peternak if any(k in rendah for k in KATA_TERNAK) else None

    for (kunci, nilai), jenis in PEMETAAN.items():
        if tag.get(kunci) == nilai:
            return jenis
    return None


def _koordinat(el: dict) -> tuple[float, float] | None:
    if "lat" in el and "lon" in el:
        return float(el["lat"]), float(el["lon"])
    pusat = el.get("center")
    return (float(pusat["lat"]), float(pusat["lon"])) if pusat else None


async def cari_tempat(lat: float, lon: float, radius_km: int) -> list[dict] | None:
    """Fetch venues around a point.

    Returns a list on success -- possibly empty, meaning "we looked and there
    is genuinely nothing mapped here" -- and None when the lookup itself
    failed (timeout, rate limit, outage).

    The distinction matters: the caller records an area as indexed so it is not
    re-queried on every request, and recording a FAILED lookup would blacklist
    that area forever. A farmer whose first attempt hit a 429 would never see
    venues again. Empty and broken are different answers.

    Failure is returned rather than raised because this is one optional screen;
    an OSM outage must not cost the farmer their ability to publish or to see
    registered buyers.
    """
    kueri = _KUERI.format(r=int(radius_km * 1000), lat=lat, lon=lon)
    try:
        async with httpx.AsyncClient(timeout=BATAS_DETIK) as klien:
            r = await klien.post(
                OVERPASS, content=kueri.encode("utf-8"),
                headers={"User-Agent": USER_AGENT},
            )
            r.raise_for_status()
            elemen = r.json().get("elements", [])
    except Exception as exc:  # noqa: BLE001 -- an optional screen must not break the request
        logger.warning(
            "Overpass tidak terjangkau (%s); wilayah TIDAK ditandai terindeks "
            "agar bisa dicoba lagi nanti.",
            exc,
        )
        return None

    hasil: list[dict] = []
    terlihat: set[str] = set()
    for el in elemen:
        tag = el.get("tags") or {}
        jenis = klasifikasikan(tag)
        if jenis is None:
            continue
        titik = _koordinat(el)
        if titik is None:
            continue

        ref = f"{el['type']}/{el['id']}"
        if ref in terlihat:
            continue
        terlihat.add(ref)

        hasil.append(
            {
                "id_tempat": f"OSM-{el['type'][0].upper()}{el['id']}",
                "nama": tag["name"].strip(),
                "jenis_usaha": jenis.value,
                "latitude": titik[0],
                "longitude": titik[1],
                "referensi_osm": ref,
            }
        )
    return hasil
