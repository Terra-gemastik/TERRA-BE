"""Shelf-life window and urgency flag -- PRD H-02, B-09.

Loads `config/shelf_life.yaml` (editable by non-engineers) and turns
commodity + days-since-harvest + storage condition into "days left".

PRD §6.8 is explicit that this stays in scope precisely because it is a date
calculation: it answers *how much time is left*, never *what it costs to move
this*. Nothing in this file may grow a distance or cost term.
"""

from __future__ import annotations

import pathlib

import yaml
from pydantic import BaseModel, ValidationError

from terra.core.config import get_settings
from terra.core.domain import (
    KondisiPenyimpanan,
    Komoditas,
    TingkatKeparahan,
)
from terra.core.errors import KonfigurasiSalah


class KonfigJendelaSimpan(BaseModel):
    versi: int
    jendela_simpan: dict[Komoditas, dict[KondisiPenyimpanan, int]]
    pengurangan_keparahan: dict[TingkatKeparahan, int]
    ambang_mendesak_hari: int


_cache: tuple[float, KonfigJendelaSimpan] | None = None


def muat(jalur: pathlib.Path | None = None) -> KonfigJendelaSimpan:
    """Read the config, re-reading whenever the file changes on disk.

    Same reasoning as the rule base: someone edits the YAML and wants the
    effect immediately, without restarting anything. Keyed on mtime, so the
    common case is a dict lookup.
    """
    global _cache

    jalur = jalur or get_settings().shelf_life_path
    try:
        mtime = jalur.stat().st_mtime
    except OSError as exc:
        raise KonfigurasiSalah(f"Tidak dapat membaca {jalur}: {exc}") from exc

    if _cache is not None and _cache[0] == mtime:
        return _cache[1]

    try:
        mentah = yaml.safe_load(jalur.read_text(encoding="utf-8"))
        konfig = KonfigJendelaSimpan.model_validate(mentah)
    except ValidationError as exc:
        raise KonfigurasiSalah(
            f"Isi {jalur.name} tidak valid: {exc.errors()[0].get('msg', exc)}",
            detail={"berkas": str(jalur)},
        ) from exc
    except yaml.YAMLError as exc:
        raise KonfigurasiSalah(f"Format YAML {jalur.name} rusak: {exc}") from exc

    _cache = (mtime, konfig)
    return konfig


def hitung_sisa_jendela(
    *,
    komoditas: Komoditas,
    lama_sejak_panen: int | None,
    kondisi_penyimpanan: KondisiPenyimpanan | None,
    tingkat_keparahan: TingkatKeparahan,
) -> int | None:
    """Days of usable window left, or None when the inputs are missing.

    PRD B-09 makes days-since-harvest and storage condition optional (P1), so
    an offer without them simply has no window. It is never guessed -- an
    invented urgency flag would be worse than none.
    """
    if lama_sejak_panen is None or kondisi_penyimpanan is None:
        return None

    konfig = muat()
    total = konfig.jendela_simpan.get(komoditas, {}).get(kondisi_penyimpanan)
    if total is None:
        return None

    pengurangan = konfig.pengurangan_keparahan.get(tingkat_keparahan, 0)
    return max(0, total - lama_sejak_panen - pengurangan)


def apakah_mendesak(sisa_jendela_hari: int | None) -> bool:
    """PRD H-02: urgency flag. Unknown window is never treated as urgent."""
    if sisa_jendela_hari is None:
        return False
    return sisa_jendela_hari <= muat().ambang_mendesak_hari
