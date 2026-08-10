"""HTTP shapes for Epic I."""

from __future__ import annotations

from pydantic import BaseModel, Field

from terra.core.domain import Komoditas


class RincianKomoditas(BaseModel):
    komoditas: Komoditas
    volume_kg: float
    nilai_rupiah: float
    jumlah_transaksi: int


class DampakResponse(BaseModel):
    """PRD I-01: cumulative impact for one user."""

    id_pengguna: str

    nilai_terpulihkan: float = Field(
        description=(
            "Total nilai produk yang berhasil disalurkan, Rupiah. Nilai kotor "
            "produk -- tanpa potongan ongkos angkut, yang memang tidak dimodelkan "
            "(PRD §3.2)."
        )
    )
    volume_dialihkan_kg: float = Field(
        description="Volume yang tersalurkan alih-alih terbuang."
    )
    jumlah_koneksi_berhasil: int = Field(
        description="Transaksi berstatus selesai."
    )

    # Context that makes the headline numbers readable rather than bare.
    jumlah_penawaran_dibuat: int = 0
    jumlah_penawaran_tersalurkan: int = 0
    tingkat_penyaluran: float | None = Field(
        default=None, description="Proporsi penawaran yang berakhir tersalurkan."
    )
    transaksi_dibatalkan: int = 0

    rincian_komoditas: list[RincianKomoditas] = Field(default_factory=list)
    catatan: str
