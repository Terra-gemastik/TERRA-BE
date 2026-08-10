"""HTTP shapes for Epic G."""

from __future__ import annotations

from pydantic import BaseModel, Field

from terra.core.domain import Komoditas, MetodeKlasifikasi, TingkatKeparahan


class KartuBerbagi(BaseModel):
    """PRD G-01: the shareable offer card, as data.

    The React Native app renders this natively and passes the result to the
    OS share sheet (G-02). The backend deliberately does not render HTML or
    an image -- there is no web surface in this product (context.md).
    """

    id_penawaran: str
    judul: str
    ringkasan: str
    komoditas: Komoditas
    volume_kg: float
    kondisi_terverifikasi: str
    tingkat_keparahan: TingkatKeparahan
    metode_klasifikasi: MetodeKlasifikasi
    # PRD F-03: buyers seeing this card must be able to tell self-reported
    # condition from CV-classified condition.
    label_verifikasi: str

    # PRD G-01: general location, never the precise pin.
    lokasi_umum: str
    mendesak: bool
    sisa_jendela_hari: int | None = None

    url_foto: str | None = None
    tautan_dalam_aplikasi: str = Field(description="Deep link kembali ke aplikasi (G-01).")

    # Ready-to-paste text for WhatsApp/Facebook, so the app does not have to
    # reimplement the wording.
    teks_siap_bagikan: str


class BuatPosRequest(BaseModel):
    """PRD G-03: a free-text post on the regional board."""

    wilayah: str = Field(examples=["Lembang, Bandung Barat"])
    isi: str = Field(min_length=3, max_length=1000)


class PosKomunitas(BaseModel):
    id_pos: str
    id_penulis: str
    nama_penulis: str | None = None
    wilayah: str
    isi: str
    waktu_dibuat: str


class PenawaranRingkasPapan(BaseModel):
    """An active offer as it appears on the board -- coarse by design."""

    id_penawaran: str
    komoditas: Komoditas
    volume_kg: float
    kondisi: str
    lokasi_umum: str
    mendesak: bool
    dilaporkan_sendiri: bool


class PapanKomunitasResponse(BaseModel):
    wilayah: str | None = None
    penawaran_aktif: list[PenawaranRingkasPapan] = Field(default_factory=list)
    pos: list[PosKomunitas] = Field(default_factory=list)
    catatan: str = Field(
        default=(
            "Papan ini bersifat informasi dan koordinasi saja. Terra tidak "
            "menggabungkan pengiriman antar petani dan tidak menghitung biaya "
            "angkut (PRD G-04, §3.2)."
        )
    )
