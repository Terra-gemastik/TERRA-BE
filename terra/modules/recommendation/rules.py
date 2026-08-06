"""Loader and validator for `config/rule_base.yaml`.

PRD C-04 requires the knowledge base to be a static, editable table rather
than anything learned. This module is the only code that reads it.

Two properties matter more than elegance here:

1. **Non-engineers edit the file.** A broken edit must produce a message that
   names the offending rule, not a pydantic traceback. See `_pesan_ramah`.
2. **Every recommendation traces to a rule.** The rule id travels with each
   option all the way into the API response (PRD C-01 acceptance, NF-06).

Run `python -m terra.modules.recommendation.rules` to check an edit.
"""

from __future__ import annotations

import pathlib
import sys

import yaml
from pydantic import BaseModel, Field, ValidationError, field_validator

from terra.core.config import get_settings
from terra.core.domain import (
    JenisUsaha,
    KondisiKode,
    Komoditas,
    TingkatKeparahan,
    TingkatUpaya,
)
from terra.core.errors import KonfigurasiSalah


class NilaiEstimasi(BaseModel):
    """PRD C-02: estimated value range.

    Produce value per kg. Never net-of-transport -- transport cost modelling
    is out of scope (PRD §3.2).
    """

    min: float = Field(ge=0)
    max: float = Field(ge=0)
    satuan: str = "Rp/kg"


class Opsi(BaseModel):
    """One disposal/sale option (PRD C-02)."""

    nama: str
    prioritas: int = Field(ge=1, le=99)
    nilai_estimasi: NilaiEstimasi
    tingkat_upaya: TingkatUpaya
    jenis_usaha_pembeli: list[JenisUsaha] = Field(default_factory=list)
    butuh_kesegaran: bool = False
    catatan: str = ""


class Aturan(BaseModel):
    """One row of the knowledge base."""

    id: str
    komoditas: Komoditas
    jenis_kondisi: list[KondisiKode] = Field(min_length=1)
    keparahan: list[TingkatKeparahan] = Field(min_length=1)
    catatan_aturan: str | None = None
    opsi: list[Opsi] = Field(min_length=1)

    def cocok(
        self,
        komoditas: Komoditas,
        jenis_kondisi: list[KondisiKode],
        keparahan: TingkatKeparahan,
    ) -> bool:
        return (
            self.komoditas is komoditas
            and keparahan in self.keparahan
            and any(k in self.jenis_kondisi for k in jenis_kondisi)
        )


class BasisPengetahuan(BaseModel):
    versi: int
    aturan: list[Aturan] = Field(min_length=1)

    @field_validator("aturan")
    @classmethod
    def _id_unik(cls, nilai: list[Aturan]) -> list[Aturan]:
        terlihat: set[str] = set()
        for aturan in nilai:
            if aturan.id in terlihat:
                raise ValueError(
                    f"ID aturan '{aturan.id}' dipakai lebih dari sekali. "
                    "Setiap aturan harus punya ID unik."
                )
            terlihat.add(aturan.id)
        return nilai

    def cari(
        self,
        komoditas: Komoditas,
        jenis_kondisi: list[KondisiKode],
        keparahan: TingkatKeparahan,
    ) -> list[Aturan]:
        return [a for a in self.aturan if a.cocok(komoditas, jenis_kondisi, keparahan)]


_cache: tuple[float, BasisPengetahuan] | None = None


def muat(jalur: pathlib.Path | None = None) -> BasisPengetahuan:
    """Read and validate the rule base, re-reading when the file changes.

    Keyed on mtime so an edit takes effect immediately during local
    development without a restart, while a steady-state request pays only a
    stat() call.
    """
    global _cache

    jalur = jalur or get_settings().rule_base_path
    try:
        mtime = jalur.stat().st_mtime
    except OSError as exc:
        raise KonfigurasiSalah(
            f"Tidak dapat membaca basis aturan di {jalur}: {exc}"
        ) from exc

    if _cache is not None and _cache[0] == mtime:
        return _cache[1]

    try:
        mentah = yaml.safe_load(jalur.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise KonfigurasiSalah(
            f"Format YAML {jalur.name} rusak: {exc}. "
            "Periksa indentasi -- gunakan spasi, bukan Tab."
        ) from exc

    try:
        basis = BasisPengetahuan.model_validate(mentah)
    except ValidationError as exc:
        raise KonfigurasiSalah(_pesan_ramah(exc, mentah, jalur)) from exc

    _cache = (mtime, basis)
    return basis


def _pesan_ramah(exc: ValidationError, mentah: object, jalur: pathlib.Path) -> str:
    """Turn a pydantic error into something a non-engineer can act on.

    Pydantic reports a path like ('aturan', 3, 'opsi', 0, 'tingkat_upaya').
    Nobody editing YAML counts list indices, so translate index 3 back into
    the rule id they actually see in the file.
    """
    galat = exc.errors()[0]
    lokasi = galat.get("loc", ())
    pesan = galat.get("msg", "nilai tidak valid")

    id_aturan = "?"
    if len(lokasi) >= 2 and lokasi[0] == "aturan" and isinstance(lokasi[1], int):
        try:
            id_aturan = mentah["aturan"][lokasi[1]].get("id", "?")  # type: ignore[index]
        except Exception:  # noqa: BLE001 -- best effort, we are already failing
            id_aturan = f"urutan ke-{lokasi[1] + 1}"

    kolom = ".".join(str(bagian) for bagian in lokasi[2:]) or "(struktur aturan)"
    return (
        f"Aturan '{id_aturan}' di {jalur.name} bermasalah pada bagian "
        f"'{kolom}': {pesan}. Lihat config/README.md untuk daftar nilai yang sah."
    )


def _periksa() -> int:
    """CLI self-check. Referenced from config/README.md."""
    try:
        basis = muat()
    except KonfigurasiSalah as exc:
        print(f"GAGAL: {exc.pesan}")
        return 1

    jumlah_opsi = sum(len(a.opsi) for a in basis.aturan)
    print(f"OK -- basis aturan versi {basis.versi}")
    print(f"  {len(basis.aturan)} aturan, {jumlah_opsi} opsi total")
    for komoditas in Komoditas:
        cocok = [a for a in basis.aturan if a.komoditas is komoditas]
        kondisi = sorted({k.value for a in cocok for k in a.jenis_kondisi})
        status = ", ".join(kondisi) if kondisi else "BELUM ADA ATURAN"
        print(f"  {komoditas.value:<8} {len(cocok)} aturan  [{status}]")
    return 0


if __name__ == "__main__":
    sys.exit(_periksa())
