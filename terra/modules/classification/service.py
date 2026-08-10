"""Classification logic -- PRD Epic B.

Everything here is REAL and stays put when the YOLO model arrives. The only
placeholder is the object bound to `self._model`, which is chosen in
`core/deps.py`.
"""

from __future__ import annotations

from datetime import datetime, timezone

from psycopg import AsyncConnection

from terra.core import events
from terra.core.config import get_settings
from terra.core.domain import (
    LABEL_KEPARAHAN,
    LABEL_KONDISI,
    KONDISI_PER_KOMODITAS,
    Citra,
    KondisiKode,
    Komoditas,
    Koordinat,
    MetodeKlasifikasi,
    Pemicu,
    RingkasanKlasifikasi,
    TingkatKeparahan,
    kombinasi_valid,
)
from terra.core.errors import TidakDitemukan, ValidasiDomain
from terra.core.geo import jarak_haversine
from terra.core.ids import PREFIX_KLASIFIKASI, buat_id
from terra.core.storage import PenyimpananCitra

from .pengklasifikasi import Pengklasifikasi
from .ports import PortPengguna
from .repository import KlasifikasiRepository
from .schemas import KlasifikasiResponse, VerifikasiCitra

MAKS_CITRA = 3  # PRD B-01: 1-3 photos


class BerkasCitra:
    """One uploaded photo plus the metadata captured with it (PRD B-02)."""

    def __init__(
        self,
        isi: bytes,
        nama: str,
        tipe_konten: str,
        waktu_ambil: str | None = None,
        koordinat: Koordinat | None = None,
    ) -> None:
        self.isi = isi
        self.nama = nama
        self.tipe_konten = tipe_konten
        self.waktu_ambil = waktu_ambil
        self.koordinat = koordinat


class ClassificationService:
    def __init__(
        self,
        conn: AsyncConnection,
        repo: KlasifikasiRepository,
        model: Pengklasifikasi,
        penyimpanan: PenyimpananCitra,
        pengguna: PortPengguna,
    ) -> None:
        self._conn = conn
        self._repo = repo
        self._model = model
        self._penyimpanan = penyimpanan
        self._pengguna = pengguna
        self._pengaturan = get_settings()

    # -- automatic path (B-01 … B-06, B-08) --------------------------------
    async def klasifikasi_otomatis(
        self,
        *,
        id_petani: str,
        komoditas: Komoditas,
        pemicu: Pemicu,
        berkas: list[BerkasCitra],
    ) -> KlasifikasiResponse:
        self._validasi_masukan(komoditas, pemicu, berkas)

        citra = [
            Citra(
                url=await self._penyimpanan.simpan(b.isi, b.nama, b.tipe_konten),
                waktu_ambil=b.waktu_ambil or datetime.now(timezone.utc).isoformat(),
                latitude=b.koordinat.latitude if b.koordinat else None,
                longitude=b.koordinat.longitude if b.koordinat else None,
            )
            for b in berkas
        ]

        hasil = await self._model.klasifikasi(
            citra=[b.isi for b in berkas], komoditas=komoditas, pemicu=pemicu
        )

        verifikasi = await self._verifikasi(id_petani, citra)
        butuh_manual = hasil.skor_keyakinan < self._pengaturan.confidence_threshold

        id_klasifikasi = buat_id(PREFIX_KLASIFIKASI)
        await self._repo.simpan(
            id_klasifikasi=id_klasifikasi,
            id_petani=id_petani,
            komoditas=komoditas,
            pemicu=pemicu,
            jenis_kondisi=hasil.jenis_kondisi,
            tingkat_keparahan=hasil.tingkat_keparahan,
            skor_keyakinan=hasil.skor_keyakinan,
            metode_klasifikasi=MetodeKlasifikasi.otomatis,
            label_bahasa=self._label(komoditas, hasil.jenis_kondisi, hasil.tingkat_keparahan),
            butuh_konfirmasi_manual=butuh_manual,
            deteksi=[d.model_dump() for d in hasil.deteksi],
            citra=citra,
            geotag_mencurigakan=verifikasi.geotag_mencurigakan,
            sumber_placeholder=hasil.sumber_placeholder,
        )

        await events.catat(
            self._conn,
            events.JenisPeristiwa.classification_completed,
            id_pengguna=id_petani,
            id_klasifikasi=id_klasifikasi,
            komoditas=komoditas.value,
            skor_keyakinan=hasil.skor_keyakinan,
            di_bawah_ambang=butuh_manual,
            sumber_placeholder=hasil.sumber_placeholder,
        )

        return KlasifikasiResponse(
            id_klasifikasi=id_klasifikasi,
            komoditas=komoditas,
            pemicu=pemicu,
            jenis_kondisi=hasil.jenis_kondisi,
            tingkat_keparahan=hasil.tingkat_keparahan,
            skor_keyakinan=hasil.skor_keyakinan,
            metode_klasifikasi=MetodeKlasifikasi.otomatis,
            label_bahasa=self._label(komoditas, hasil.jenis_kondisi, hasil.tingkat_keparahan),
            penjelasan=self._penjelasan(hasil.skor_keyakinan, butuh_manual),
            butuh_konfirmasi_manual=butuh_manual,
            tindakan_disarankan=self._tindakan(butuh_manual),
            deteksi=hasil.deteksi,
            citra=citra,
            verifikasi=verifikasi,
            sumber_placeholder=hasil.sumber_placeholder,
        )

    # -- manual path (B-07) ------------------------------------------------
    async def klasifikasi_manual(
        self,
        *,
        id_petani: str,
        komoditas: Komoditas,
        pemicu: Pemicu,
        jenis_kondisi: list[KondisiKode],
        tingkat_keparahan: TingkatKeparahan,
        citra: list[Citra],
        koordinat_ambil: Koordinat | None,
    ) -> KlasifikasiResponse:
        if not kombinasi_valid(komoditas, pemicu):
            raise ValidasiDomain(
                "Sayuran daun hanya didukung untuk skenario kelebihan pasokan, "
                "bukan cacat mutu (PRD B-03).",
            )

        diizinkan = KONDISI_PER_KOMODITAS[komoditas]
        salah = [k.value for k in jenis_kondisi if k not in diizinkan]
        if salah:
            raise ValidasiDomain(
                f"Kondisi {', '.join(salah)} tidak berlaku untuk komoditas {komoditas.value}.",
                detail={"kondisi_valid": [k.value for k in diizinkan]},
            )

        if KondisiKode.K0 in jenis_kondisi and tingkat_keparahan is not TingkatKeparahan.tidak_ada:
            raise ValidasiDomain(
                "K0 berarti tidak ada cacat, jadi tingkat keparahan harus 'tidak_ada'."
            )

        verifikasi = await self._verifikasi(id_petani, citra)

        id_klasifikasi = buat_id(PREFIX_KLASIFIKASI)
        label = self._label(komoditas, jenis_kondisi, tingkat_keparahan)
        await self._repo.simpan(
            id_klasifikasi=id_klasifikasi,
            id_petani=id_petani,
            komoditas=komoditas,
            pemicu=pemicu,
            jenis_kondisi=jenis_kondisi,
            tingkat_keparahan=tingkat_keparahan,
            # No confidence for self-report: a fabricated 1.0 would read as
            # model certainty. Consumers key off metode_klasifikasi (F-03).
            skor_keyakinan=None,
            metode_klasifikasi=MetodeKlasifikasi.manual_dilaporkan_sendiri,
            label_bahasa=label,
            butuh_konfirmasi_manual=False,
            deteksi=[],
            citra=citra,
            geotag_mencurigakan=verifikasi.geotag_mencurigakan,
            sumber_placeholder=False,  # a human said it; no model involved
        )

        await events.catat(
            self._conn,
            events.JenisPeristiwa.manual_fallback_used,
            id_pengguna=id_petani,
            id_klasifikasi=id_klasifikasi,
            komoditas=komoditas.value,
        )

        return KlasifikasiResponse(
            id_klasifikasi=id_klasifikasi,
            komoditas=komoditas,
            pemicu=pemicu,
            jenis_kondisi=jenis_kondisi,
            tingkat_keparahan=tingkat_keparahan,
            skor_keyakinan=None,
            metode_klasifikasi=MetodeKlasifikasi.manual_dilaporkan_sendiri,
            label_bahasa=label,
            penjelasan=(
                "Kondisi dilaporkan sendiri oleh petani, tanpa pemeriksaan foto "
                "otomatis. Penawaran akan ditandai 'dilaporkan sendiri' saat "
                "dilihat pembeli."
            ),
            butuh_konfirmasi_manual=False,
            tindakan_disarankan="Lanjutkan membuat penawaran.",
            deteksi=[],
            citra=citra,
            verifikasi=verifikasi,
            sumber_placeholder=False,
        )

    # -- published to other modules ---------------------------------------
    async def ambil(self, id_klasifikasi: str) -> RingkasanKlasifikasi | None:
        return await self._repo.ambil(id_klasifikasi)

    async def ambil_atau_gagal(self, id_klasifikasi: str) -> RingkasanKlasifikasi:
        hasil = await self._repo.ambil(id_klasifikasi)
        if hasil is None:
            raise TidakDitemukan(f"Klasifikasi {id_klasifikasi} tidak ditemukan.")
        return hasil

    async def pemilik(self, id_klasifikasi: str) -> str | None:
        return await self._repo.id_petani(id_klasifikasi)

    # -- internals ---------------------------------------------------------
    def _validasi_masukan(
        self, komoditas: Komoditas, pemicu: Pemicu, berkas: list[BerkasCitra]
    ) -> None:
        # PRD §6.2 edge case: no photo -> block with a clear message.
        if not berkas:
            raise ValidasiDomain(
                "Minimal satu foto diperlukan. Gunakan jalur klasifikasi manual "
                "jika tidak dapat mengambil foto."
            )
        if len(berkas) > MAKS_CITRA:
            raise ValidasiDomain(f"Maksimal {MAKS_CITRA} foto per klasifikasi (B-01).")
        if any(not b.isi for b in berkas):
            raise ValidasiDomain("Salah satu berkas foto kosong.")
        if not kombinasi_valid(komoditas, pemicu):
            raise ValidasiDomain(
                "Sayuran daun hanya didukung untuk skenario kelebihan pasokan, "
                "bukan cacat mutu (PRD B-03). Umur simpannya 3-4 hari, terlalu "
                "singkat untuk alur sortir cacat."
            )

    async def _verifikasi(self, id_petani: str, citra: list[Citra]) -> VerifikasiCitra:
        """PRD F-01/F-02 checks. Reports; never blocks."""
        lengkap = bool(citra) and all(
            c.waktu_ambil and c.latitude is not None and c.longitude is not None
            for c in citra
        )

        pengguna = await self._pengguna.ambil(id_petani)
        jarak: float | None = None
        if pengguna is not None:
            jarak_terjauh = [
                jarak_haversine(
                    pengguna.koordinat.latitude,
                    pengguna.koordinat.longitude,
                    c.latitude,
                    c.longitude,
                )
                for c in citra
                if c.latitude is not None and c.longitude is not None
            ]
            if jarak_terjauh:
                jarak = round(max(jarak_terjauh), 2)

        mencurigakan = jarak is not None and jarak > self._pengaturan.geotag_tolerance_km

        if not lengkap:
            catatan = (
                "Metadata tangkapan tidak lengkap. Foto sebaiknya diambil "
                "langsung dari kamera aplikasi agar waktu dan lokasi tercatat (F-01)."
            )
        elif mencurigakan:
            catatan = (
                f"Lokasi foto berjarak {jarak} km dari lokasi terdaftar petani, "
                f"melebihi batas {self._pengaturan.geotag_tolerance_km} km. "
                "Ditandai untuk ditinjau (F-02)."
            )
        else:
            catatan = "Metadata tangkapan lengkap dan konsisten dengan lokasi terdaftar."

        return VerifikasiCitra(
            metadata_lengkap=lengkap,
            geotag_mencurigakan=mencurigakan,
            jarak_dari_lokasi_terdaftar_km=jarak,
            catatan=catatan,
        )

    def _label(
        self,
        komoditas: Komoditas,
        kondisi: list[KondisiKode],
        keparahan: TingkatKeparahan,
    ) -> str:
        """PRD B-08: plain language, no raw class codes."""
        bagian = [LABEL_KONDISI[k].lower() for k in kondisi]
        if len(bagian) == 1:
            deskripsi = bagian[0]
        else:
            deskripsi = ", ".join(bagian[:-1]) + f" dan {bagian[-1]}"

        if keparahan is TingkatKeparahan.tidak_ada:
            return f"{komoditas.value.capitalize()}: {deskripsi}"
        return (
            f"{komoditas.value.capitalize()}: {deskripsi} "
            f"({LABEL_KEPARAHAN[keparahan]})"
        )

    def _penjelasan(self, keyakinan: float, butuh_manual: bool) -> str:
        """PRD B-06 user story: explain WHY the system is uncertain."""
        if not butuh_manual:
            return (
                f"Sistem cukup yakin dengan hasil ini (tingkat keyakinan "
                f"{keyakinan:.0%})."
            )
        return (
            f"Tingkat keyakinan hanya {keyakinan:.0%}, di bawah ambang "
            f"{self._pengaturan.confidence_threshold:.0%}. Ini biasanya terjadi "
            "bila foto kurang terang, terlalu jauh, atau memuat lebih dari satu "
            "jenis komoditas dalam satu gambar."
        )

    def _tindakan(self, butuh_manual: bool) -> str:
        if not butuh_manual:
            return "Lanjutkan membuat penawaran."
        return (
            "Ambil ulang foto dengan pencahayaan lebih baik dan satu komoditas "
            "saja, atau pilih kondisi secara manual."
        )
