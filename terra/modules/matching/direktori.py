"""Loader for the open-data venue directory (`config/direktori_osm.yaml`).

WHY THIS EXISTS
    A recommendation can name a destination ("titip ke pasar induk") long
    before any buyer registers. This file turns that abstract destination into
    somewhere the farmer can actually go, using OpenStreetMap.

    It is deliberately SEPARATE from registered buyer demand. A demand posting
    means "someone wants this, now". A directory entry only means "a place of
    this type exists here". Merging the two would let an unverified building
    masquerade as a buyer, so `MatchingService` keeps them on different
    endpoints and the app shows them on different screens.

LICENCE -- READ BEFORE CHANGING ANYTHING HERE
    The data is OpenStreetMap under ODbL 1.0. Attribution is mandatory
    wherever it is displayed, which is why `atribusi` is carried in the model
    and returned in the API response rather than left to the client to
    remember. Do not drop that field.

    Follows the same mtime-cached pattern as
    `terra/modules/recommendation/rules.py`, so editing or regenerating the
    file takes effect without a restart in local development.

MISSING FILE IS NOT AN ERROR
    Nobody has to run the ingest script for the app to work. If the file is
    absent, this returns an empty directory and the endpoint says so plainly.
    That matches how the rest of the codebase degrades -- see
    `terra/core/deps.py`.
"""

from __future__ import annotations

import pathlib

import yaml
from pydantic import BaseModel, Field, ValidationError

from terra.core.config import get_settings
from terra.core.domain import JenisUsaha, Koordinat
from terra.core.errors import KonfigurasiSalah


class EntriDirektori(BaseModel):
    """One venue. No contact fields exist here on purpose -- see the ingest
    script: contacts enter the product through consent, never a scraper."""

    id: str
    nama: str
    jenis_usaha: JenisUsaha
    koordinat: Koordinat
    sumber: str = "osm"
    referensi_osm: str | None = None
    status_verifikasi: str = "dari_sumber_terbuka"


class Direktori(BaseModel):
    versi: int = 1
    sumber: str = "osm"
    lisensi: str = "ODbL-1.0"
    atribusi: str = "© OpenStreetMap contributors"
    entri: list[EntriDirektori] = Field(default_factory=list)


KOSONG = Direktori(entri=[])

_cache: tuple[float, Direktori] | None = None


def muat(jalur: pathlib.Path | None = None) -> Direktori:
    """Read and validate the directory, re-reading when the file changes."""
    global _cache

    jalur = jalur or get_settings().direktori_osm_path
    try:
        mtime = jalur.stat().st_mtime
    except OSError:
        # Not generated yet. A missing directory is a normal state, not a
        # failure -- the endpoint reports "belum ada data" and moves on.
        return KOSONG

    if _cache is not None and _cache[0] == mtime:
        return _cache[1]

    try:
        mentah = yaml.safe_load(jalur.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise KonfigurasiSalah(
            f"Format YAML {jalur.name} rusak: {exc}. Berkas ini dihasilkan "
            "otomatis -- jalankan ulang `python -m scripts.ingest_osm`."
        ) from exc

    if not mentah:
        return KOSONG

    try:
        direktori = Direktori.model_validate(mentah)
    except ValidationError as exc:
        raise KonfigurasiSalah(
            f"Isi {jalur.name} tidak sesuai format: {exc.errors()[0].get('msg', '')}. "
            "Jangan diedit dengan tangan -- jalankan ulang "
            "`python -m scripts.ingest_osm`."
        ) from exc

    _cache = (mtime, direktori)
    return direktori
