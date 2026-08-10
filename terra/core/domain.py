"""Shared domain vocabulary.

Two kinds of thing live here:

1. **Enums** taken verbatim from PRD §8/§11. Per context.md, domain entity and
   field names stay in Indonesian exactly as the PRD writes them, so the code
   and the team's documents never drift apart.

2. **Cross-seam DTOs** -- the small data shapes that pass between modules.
   They live in `core` rather than in any one module so that neither side of a
   seam has to import the other. `matching` can hand `trust` a user id and get
   a `RingkasanReputasi` back without either module importing the other.

Nothing here touches the database or FastAPI. It is pure vocabulary.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


# --------------------------------------------------------------------------
# Enums (PRD §8, §11)
# --------------------------------------------------------------------------
class Peran(str, Enum):
    """PRD A-01: role chosen at signup."""

    petani = "petani"
    pembeli = "pembeli"


class Komoditas(str, Enum):
    """PRD B-03. `daun` is oversupply-only -- see `kombinasi_valid` below."""

    tomat = "tomat"
    kentang = "kentang"
    wortel = "wortel"
    jagung = "jagung"
    daun = "daun"


class Pemicu(str, Enum):
    """PRD B-04: what prompted the listing."""

    cacat_mutu = "cacat_mutu"
    kelebihan_pasokan = "kelebihan_pasokan"


class KondisiKode(str, Enum):
    """PRD §11 condition taxonomy."""

    K0 = "K0"  # mulus / tanpa cacat  (oversupply case)
    K1 = "K1"  # cacat bentuk / ukuran
    K2 = "K2"  # memar / kerusakan fisik
    K3 = "K3"  # busuk sebagian
    K4 = "K4"  # terlalu matang
    K5 = "K5"  # kerusakan hama
    K6 = "K6"  # layu / menguning (sayuran daun)


class TingkatKeparahan(str, Enum):
    tidak_ada = "tidak_ada"
    ringan = "ringan"
    sedang = "sedang"
    berat = "berat"


class MetodeKlasifikasi(str, Enum):
    """PRD B-07/F-03: self-reported listings stay visibly distinguishable."""

    otomatis = "otomatis"
    manual_dilaporkan_sendiri = "manual_dilaporkan_sendiri"


class KondisiPenyimpanan(str, Enum):
    terbuka = "terbuka"
    tertutup = "tertutup"
    berpendingin = "berpendingin"


class StatusPenawaran(str, Enum):
    baru = "baru"
    dicocokkan = "dicocokkan"
    tersalurkan = "tersalurkan"
    kedaluwarsa = "kedaluwarsa"


class StatusPermintaan(str, Enum):
    aktif = "aktif"
    terpenuhi = "terpenuhi"
    kedaluwarsa = "kedaluwarsa"


class JenisUsaha(str, Enum):
    """PRD A-03: buyer business type."""

    pengolah_pangan = "pengolah_pangan"
    peternak = "peternak"
    produsen_kompos = "produsen_kompos"
    lainnya = "lainnya"


class TingkatUpaya(str, Enum):
    """PRD C-02: how much work a recommendation asks of the farmer."""

    rendah = "rendah"
    sedang = "sedang"
    tinggi = "tinggi"


class StatusTransaksi(str, Enum):
    disepakati = "disepakati"
    selesai = "selesai"
    dibatalkan_pembeli = "dibatalkan_pembeli"
    dibatalkan_petani = "dibatalkan_petani"


class StatusLaporan(str, Enum):
    menunggu = "menunggu"
    terkonfirmasi = "terkonfirmasi"
    ditolak = "ditolak"


# --------------------------------------------------------------------------
# Ordering helpers
# --------------------------------------------------------------------------
URUTAN_KEPARAHAN: dict[TingkatKeparahan, int] = {
    TingkatKeparahan.tidak_ada: 0,
    TingkatKeparahan.ringan: 1,
    TingkatKeparahan.sedang: 2,
    TingkatKeparahan.berat: 3,
}


def keparahan_dalam_batas(
    keparahan: TingkatKeparahan, batas: TingkatKeparahan
) -> bool:
    """PRD E-01/D-02: is this severity within a buyer's severity ceiling?"""
    return URUTAN_KEPARAHAN[keparahan] <= URUTAN_KEPARAHAN[batas]


# Which condition codes can plausibly occur per commodity. Used to keep the
# mock classifier honest and to validate manual classification input.
KONDISI_PER_KOMODITAS: dict[Komoditas, list[KondisiKode]] = {
    Komoditas.tomat: [
        KondisiKode.K0,
        KondisiKode.K1,
        KondisiKode.K2,
        KondisiKode.K3,
        KondisiKode.K4,
    ],
    Komoditas.kentang: [
        KondisiKode.K0,
        KondisiKode.K1,
        KondisiKode.K2,
        KondisiKode.K3,
        KondisiKode.K5,
    ],
    Komoditas.wortel: [
        KondisiKode.K0,
        KondisiKode.K1,
        KondisiKode.K2,
        KondisiKode.K3,
    ],
    Komoditas.jagung: [
        KondisiKode.K0,
        KondisiKode.K1,
        KondisiKode.K3,
        KondisiKode.K5,
    ],
    # Leafy greens: oversupply (K0) or wilting (K6) only.
    Komoditas.daun: [KondisiKode.K0, KondisiKode.K6],
}


def kombinasi_valid(komoditas: Komoditas, pemicu: Pemicu) -> bool:
    """PRD B-03: `daun` is supported for the oversupply scenario only.

    Leafy greens spoil in 3-4 days, which is too tight a window for the
    defect-sorting path (PRD §3.2, context.md "Domain Quick Reference").
    """
    return not (komoditas is Komoditas.daun and pemicu is Pemicu.cacat_mutu)


# Plain-language labels. PRD B-08: never show raw class codes to a farmer.
LABEL_KONDISI: dict[KondisiKode, str] = {
    KondisiKode.K0: "Mulus, tanpa cacat",
    KondisiKode.K1: "Bentuk atau ukuran tidak seragam",
    KondisiKode.K2: "Memar atau lecet",
    KondisiKode.K3: "Busuk sebagian",
    KondisiKode.K4: "Terlalu matang",
    KondisiKode.K5: "Bekas serangan hama",
    KondisiKode.K6: "Layu atau menguning",
}

LABEL_KEPARAHAN: dict[TingkatKeparahan, str] = {
    TingkatKeparahan.tidak_ada: "tidak ada kerusakan",
    TingkatKeparahan.ringan: "kerusakan ringan",
    TingkatKeparahan.sedang: "kerusakan sedang",
    TingkatKeparahan.berat: "kerusakan berat",
}


# --------------------------------------------------------------------------
# Cross-seam DTOs
# --------------------------------------------------------------------------
class Koordinat(BaseModel):
    """PRD §8 GeoPoint."""

    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class Citra(BaseModel):
    """One photo attached to an offer (PRD §8 `citra`, B-02).

    `waktu_ambil` and the capture coordinates come from the device at capture
    time. PRD F-01 requires in-app capture rather than gallery upload; the
    backend enforces the *presence* of this metadata, which is as far as
    server-side verification can go.
    """

    url: str
    waktu_ambil: str
    latitude: float | None = None
    longitude: float | None = None


class RingkasanReputasi(BaseModel):
    """What `trust` publishes about a user (PRD F-05, F-06, F-07, D-05)."""

    id_pengguna: str
    peran: Peran
    jumlah_transaksi: int = 0
    skor_rata_rata: float | None = None
    jumlah_laporan_ketidaksesuaian: int = 0
    jumlah_pembatalan_sepihak: int = 0
    tingkat_akurasi_deskripsi: float | None = None
    # PRD F-06 acceptance: never a bare star rating. This spells out what the
    # numbers are derived from so the counterparty can see the basis.
    ringkasan_teks: str = "Belum ada riwayat transaksi"


class RingkasanPengguna(BaseModel):
    """What `onboarding` publishes about a user to other modules."""

    id_pengguna: str
    nama: str
    peran: Peran
    koordinat: Koordinat
    alamat_umum: str | None = None
    nomor_whatsapp: str | None = None
    jenis_usaha: JenisUsaha | None = None
    nama_usaha: str | None = None
    komoditas_utama: list[Komoditas] = Field(default_factory=list)


class RingkasanPenawaran(BaseModel):
    """What `listings` publishes about a farmer offer to other modules."""

    id_penawaran: str
    id_petani: str
    pemicu: Pemicu
    komoditas: Komoditas
    jenis_kondisi: list[KondisiKode]
    tingkat_keparahan: TingkatKeparahan
    metode_klasifikasi: MetodeKlasifikasi
    skor_keyakinan: float | None
    volume: float
    lama_sejak_panen: int | None
    kondisi_penyimpanan: KondisiPenyimpanan | None
    sisa_jendela_hari: int | None
    mendesak: bool
    koordinat: Koordinat
    status: StatusPenawaran
    citra: list[Citra] = Field(default_factory=list)


class RentangHarga(BaseModel):
    """PRD E-01 `rentang_harga`.

    The price a buyer offers per kg OF PRODUCE. Not a shipping rate, not a
    net-of-transport figure -- transport cost modelling is out of scope
    (PRD §3.2).
    """

    min: float | None = None
    max: float | None = None
    satuan: str = "Rp/kg"


class RingkasanPermintaan(BaseModel):
    """What `listings` publishes about a buyer demand to other modules."""

    id_permintaan: str
    id_pembeli: str
    jenis_usaha: JenisUsaha
    komoditas_dicari: list[Komoditas]
    kondisi_diterima: list[KondisiKode]
    keparahan_maksimal: TingkatKeparahan
    volume_minimum: float
    volume_dibutuhkan: float
    radius_maksimal: int
    rentang_harga: RentangHarga = Field(default_factory=RentangHarga)
    koordinat: Koordinat
    status: StatusPermintaan


class RingkasanKlasifikasi(BaseModel):
    """What `classification` publishes to whoever turns a run into an offer."""

    id_klasifikasi: str
    komoditas: Komoditas
    pemicu: Pemicu
    jenis_kondisi: list[KondisiKode]
    tingkat_keparahan: TingkatKeparahan
    skor_keyakinan: float
    metode_klasifikasi: MetodeKlasifikasi
    label_bahasa: str
    butuh_konfirmasi_manual: bool
    citra: list[Citra] = Field(default_factory=list)


class KetersediaanPembeli(BaseModel):
    """PRD C-03: does a buyer for this recommendation actually exist nearby?

    Deliberately thin -- a count and the nearest distance, nothing about who.
    A recommendation only needs to say "yes, N buyers within X km can take
    this" or "no match found, informational only". The buyer list itself is
    the matching endpoint's job.
    """

    ada: bool = False
    jumlah: int = 0
    jarak_terdekat_km: float | None = None


class RingkasanTransaksi(BaseModel):
    """What `trust` publishes about a completed deal (dashboard reads these)."""

    id_transaksi: str
    id_penawaran: str | None
    id_petani: str
    id_pembeli: str
    komoditas: Komoditas
    volume: float
    nilai_total: float
    status: StatusTransaksi
    waktu_selesai: str | None = None
