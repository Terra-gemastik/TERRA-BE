"""HTTP shapes for Epic C."""

from __future__ import annotations

from pydantic import BaseModel, Field

from terra.core.domain import (
    JenisUsaha,
    KetersediaanPembeli,
    KondisiKode,
    Komoditas,
    TingkatKeparahan,
    TingkatUpaya,
)

from .rules import NilaiEstimasi


class OpsiRekomendasi(BaseModel):
    """One recommendation shown to a farmer (PRD C-02, C-03)."""

    nama: str
    nilai_estimasi: NilaiEstimasi
    tingkat_upaya: TingkatUpaya
    catatan: str
    jenis_usaha_pembeli: list[JenisUsaha] = Field(default_factory=list)

    # PRD C-03
    ketersediaan_pembeli: KetersediaanPembeli
    keterangan_pembeli: str

    # PRD C-01 acceptance + NF-06: the rule this came from. Every option can
    # name its source; an option without one is a bug, not a fallback.
    id_aturan: str
    dasar_aturan: str

    # PRD C-05: set when the option was pushed down for freshness reasons.
    penyesuaian: str | None = None


class RekomendasiResponse(BaseModel):
    id_penawaran: str
    komoditas: Komoditas
    jenis_kondisi: list[KondisiKode]
    tingkat_keparahan: TingkatKeparahan
    sisa_jendela_hari: int | None = None
    opsi: list[OpsiRekomendasi] = Field(default_factory=list)
    # Populated when no rule matched, so the caller never has to guess why the
    # list is empty.
    catatan: str | None = None
    versi_basis_aturan: int
