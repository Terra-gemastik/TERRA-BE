"""HTTP shapes for Epic F."""

from __future__ import annotations

from pydantic import BaseModel, Field

from terra.core.domain import (
    Citra,
    KondisiKode,
    RingkasanTransaksi,
    StatusLaporan,
)


class BuatTransaksiRequest(BaseModel):
    """Record that a deal was agreed.

    Terra does not process payment or hold escrow (PRD §3.2) -- this is a
    record that two parties agreed, which is what both reputation directions
    and the impact dashboard are computed from.
    """

    id_penawaran: str
    id_pembeli: str
    volume: float = Field(gt=0, description="kg yang disepakati")
    nilai_total: float = Field(
        ge=0,
        description="Nilai produk yang disepakati, Rupiah. Tanpa komponen ongkos angkut.",
    )


class SelesaikanTransaksiRequest(BaseModel):
    """PRD §10.1 step 8: both parties rate each other."""

    rating_untuk_petani: int | None = Field(default=None, ge=1, le=5)
    rating_untuk_pembeli: int | None = Field(default=None, ge=1, le=5)
    nilai_total: float | None = Field(
        default=None, ge=0, description="Koreksi nilai akhir bila berbeda dari kesepakatan."
    )


class BatalkanTransaksiRequest(BaseModel):
    alasan: str | None = None


class BuatLaporanRequest(BaseModel):
    """PRD F-04: post-transaction mismatch report with comparison photo."""

    id_transaksi: str
    kondisi_ditemukan: list[KondisiKode] = Field(
        min_length=1, description="Kondisi sebenarnya yang ditemukan saat barang diterima."
    )
    catatan: str | None = None
    foto_pembanding: list[Citra] = Field(
        default_factory=list, description="Foto pembanding saat barang diterima."
    )


class LaporanResponse(BaseModel):
    id_laporan: str
    id_transaksi: str
    id_pelapor: str
    id_terlapor: str
    kondisi_diklaim: list[KondisiKode]
    kondisi_ditemukan: list[KondisiKode]
    catatan: str | None = None
    foto_pembanding: list[Citra] = Field(default_factory=list)
    status: StatusLaporan
    waktu_dibuat: str
    keterangan_dampak: str


class TinjauLaporanRequest(BaseModel):
    status: StatusLaporan = Field(
        description="terkonfirmasi atau ditolak. Hanya laporan terkonfirmasi yang memengaruhi skor."
    )


class TransaksiResponse(RingkasanTransaksi):
    pass
