"""HTTP shapes for farmer offers and buyer demands."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, model_validator

from terra.core.domain import (
    Citra,
    JenisUsaha,
    KondisiKode,
    KondisiPenyimpanan,
    Komoditas,
    Koordinat,
    MetodeKlasifikasi,
    Pemicu,
    RentangHarga,
    StatusPenawaran,
    StatusPermintaan,
    TingkatKeparahan,
)


class BuatPenawaranRequest(BaseModel):
    """Publish harvest for matching.

    Two ways in, matching PRD §10.1:

    * **From a classification** -- pass `id_klasifikasi` and the commodity and
      condition fields are taken from that run.
    * **Self-reported** -- omit `id_klasifikasi` and supply `komoditas`,
      `pemicu`, `jenis_kondisi` and `tingkat_keparahan` yourself. The offer is
      tagged `manual_dilaporkan_sendiri` (PRD B-07, F-03).
    """

    id_klasifikasi: str | None = Field(default=None, examples=["kls_1a2b3c4d5e"])

    komoditas: Komoditas | None = None
    pemicu: Pemicu | None = None
    jenis_kondisi: list[KondisiKode] | None = None
    tingkat_keparahan: TingkatKeparahan | None = None
    citra: list[Citra] = Field(default_factory=list)

    volume: float = Field(gt=0, description="kg", examples=[120.0])

    # PRD B-09 -- optional; drives sisa_jendela_hari and the urgency flag.
    lama_sejak_panen: int | None = Field(default=None, ge=0, examples=[2])
    kondisi_penyimpanan: KondisiPenyimpanan | None = None

    koordinat: Koordinat | None = Field(
        default=None,
        description="Kosongkan untuk memakai lokasi terdaftar petani (A-02).",
    )

    @model_validator(mode="after")
    def _cukup_informasi(self) -> "BuatPenawaranRequest":
        if self.id_klasifikasi:
            return self
        wajib = {
            "komoditas": self.komoditas,
            "pemicu": self.pemicu,
            "jenis_kondisi": self.jenis_kondisi,
            "tingkat_keparahan": self.tingkat_keparahan,
        }
        kosong = [nama for nama, nilai in wajib.items() if not nilai]
        if kosong:
            raise ValueError(
                "Tanpa id_klasifikasi, kolom berikut wajib diisi: "
                + ", ".join(kosong)
            )
        return self


class PenawaranResponse(BaseModel):
    id_penawaran: str
    id_petani: str
    pemicu: Pemicu
    komoditas: Komoditas
    jenis_kondisi: list[KondisiKode]
    tingkat_keparahan: TingkatKeparahan
    skor_keyakinan: float | None
    metode_klasifikasi: MetodeKlasifikasi
    # PRD F-03: buyers must be able to see this came from self-report.
    dilaporkan_sendiri: bool
    volume: float
    lama_sejak_panen: int | None = None
    kondisi_penyimpanan: KondisiPenyimpanan | None = None
    sisa_jendela_hari: int | None = Field(
        default=None, description="Perkiraan sisa hari layak salur (H-02)."
    )
    mendesak: bool
    keterangan_jendela: str
    koordinat: Koordinat
    status: StatusPenawaran
    citra: list[Citra] = Field(default_factory=list)

    # PRD E-02/E-03: how many standing buyer demands this offer hit on
    # creation, and therefore how many buyers were notified.
    jumlah_permintaan_cocok: int = 0


class BuatPermintaanRequest(BaseModel):
    """PRD E-01: buyer posts standing demand (the reverse flow)."""

    komoditas_dicari: list[Komoditas] = Field(min_length=1, examples=[["tomat"]])
    kondisi_diterima: list[KondisiKode] = Field(
        min_length=1, examples=[["K0", "K1", "K2"]]
    )
    keparahan_maksimal: TingkatKeparahan = Field(
        description="Batas atas keparahan yang masih diterima."
    )
    volume_minimum: float = Field(
        default=0, ge=0, description="kg. Penawaran di bawah ini tidak ditampilkan (D-04)."
    )
    volume_dibutuhkan: float = Field(gt=0, description="kg", examples=[500.0])
    radius_maksimal: int = Field(default=50, gt=0, le=500, description="km (D-02)")
    rentang_harga: RentangHarga = Field(
        default_factory=RentangHarga,
        description="Harga yang ditawarkan pembeli per kg PRODUK. Bukan ongkos angkut.",
    )
    koordinat: Koordinat | None = Field(
        default=None, description="Kosongkan untuk memakai lokasi terdaftar pembeli."
    )
    berlaku_hingga: datetime | None = Field(
        default=None, description="Kedaluwarsa otomatis (E-04)."
    )


class PermintaanResponse(BaseModel):
    id_permintaan: str
    id_pembeli: str
    jenis_usaha: JenisUsaha
    komoditas_dicari: list[Komoditas]
    kondisi_diterima: list[KondisiKode]
    keparahan_maksimal: TingkatKeparahan
    volume_minimum: float
    volume_dibutuhkan: float
    radius_maksimal: int
    rentang_harga: RentangHarga
    koordinat: Koordinat
    status: StatusPermintaan
