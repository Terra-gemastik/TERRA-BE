"""HTTP shapes for Epic B."""

from __future__ import annotations

from pydantic import BaseModel, Field

from terra.core.domain import (
    Citra,
    KondisiKode,
    Komoditas,
    Koordinat,
    MetodeKlasifikasi,
    Pemicu,
    TingkatKeparahan,
)

from .pengklasifikasi import Deteksi


class VerifikasiCitra(BaseModel):
    """Trust signals attached to a classification (PRD F-01, F-02).

    Server-side verification can only go so far: the backend cannot prove a
    photo came from the in-app camera rather than the gallery. What it can do
    is check that the capture metadata PRD B-02 requires is actually present,
    and compare the geotag against the farmer's registered location. Both
    outcomes are reported, never silently swallowed.
    """

    metadata_lengkap: bool = Field(
        description="Waktu ambil dan koordinat tersedia untuk setiap foto (B-02)."
    )
    geotag_mencurigakan: bool = Field(
        description="Geotag jauh dari lokasi terdaftar petani (F-02). Ditandai untuk ditinjau, bukan ditolak."
    )
    jarak_dari_lokasi_terdaftar_km: float | None = None
    catatan: str


class KlasifikasiResponse(BaseModel):
    id_klasifikasi: str
    komoditas: Komoditas
    pemicu: Pemicu
    jenis_kondisi: list[KondisiKode]
    tingkat_keparahan: TingkatKeparahan
    skor_keyakinan: float | None = Field(
        description="Kosong untuk klasifikasi manual -- lihat metode_klasifikasi."
    )
    metode_klasifikasi: MetodeKlasifikasi

    # PRD B-08: plain language, never raw class codes.
    label_bahasa: str
    penjelasan: str

    # PRD B-06: below-threshold results do not silently proceed.
    butuh_konfirmasi_manual: bool
    tindakan_disarankan: str

    deteksi: list[Deteksi] = Field(default_factory=list)
    citra: list[Citra] = Field(default_factory=list)
    verifikasi: VerifikasiCitra

    sumber_placeholder: bool = Field(
        description=(
            "TRUE selama model YOLO belum terpasang dan hasil berasal dari "
            "pengklasifikasi tiruan. Lihat modules/classification/pengklasifikasi_mock.py."
        )
    )


class KlasifikasiManualRequest(BaseModel):
    """PRD B-07: the manual path a farmer can always fall back to.

    The resulting listing is tagged `manual_dilaporkan_sendiri` and stays
    visibly distinguishable from CV-classified listings wherever a buyer sees
    it (PRD F-03).
    """

    komoditas: Komoditas
    pemicu: Pemicu
    jenis_kondisi: list[KondisiKode] = Field(min_length=1, examples=[["K2"]])
    tingkat_keparahan: TingkatKeparahan
    citra: list[Citra] = Field(
        default_factory=list,
        description="Opsional. Foto yang sudah diunggah sebelumnya, jika ada.",
    )
    koordinat_ambil: Koordinat | None = None
