"""HTTP shapes for Epics D and E."""

from __future__ import annotations

from pydantic import BaseModel, Field

from terra.core.domain import (
    JenisUsaha,
    Komoditas,
    RentangHarga,
    RingkasanReputasi,
    TingkatKeparahan,
)


class PembeliCocok(BaseModel):
    """One ranked buyer in the forward flow (PRD D-03 … D-06)."""

    id_permintaan: str
    id_pembeli: str
    nama: str
    nama_usaha: str | None = None
    jenis_usaha: JenisUsaha
    alamat_umum: str | None = None

    jarak_km: float = Field(description="Haversine, PRD D-01.")
    skor_relevansi: float
    # PRD NF-06: the full breakdown behind the ranking.
    alasan: dict

    volume_dibutuhkan: float
    volume_minimum: float
    keparahan_maksimal: TingkatKeparahan
    rentang_harga: RentangHarga

    # PRD D-05 / F-07 -- absent if the trust module is unavailable.
    reputasi: RingkasanReputasi | None = None

    # PRD D-06
    tautan_whatsapp: str | None = None


class HasilPencocokanResponse(BaseModel):
    id_penawaran: str
    komoditas: Komoditas
    jumlah_cocok: int
    pembeli: list[PembeliCocok] = Field(default_factory=list)

    # PRD D acceptance criteria: an empty list must explain itself rather than
    # just being empty.
    pesan: str
    # How many candidates fell out at each filter, so a farmer (or a judge)
    # can see why the list is short.
    ringkasan_penyaringan: dict[str, int] = Field(default_factory=dict)


class KecocokanTercatat(BaseModel):
    """A stored match, as shown to a buyer in the reverse flow."""

    id_kecocokan: str
    id_penawaran: str
    id_permintaan: str | None
    arah: str = Field(description="'maju' = petani mencari, 'balik' = permintaan tersentuh.")
    jarak_km: float
    skor_relevansi: float
    alasan: dict
    waktu_dibuat: str
