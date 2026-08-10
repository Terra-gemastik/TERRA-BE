"""Offer and demand lifecycle."""

from __future__ import annotations

from datetime import datetime

from psycopg import AsyncConnection

from terra.core import events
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
    RingkasanPenawaran,
    RingkasanPermintaan,
    StatusPenawaran,
    StatusPermintaan,
    TingkatKeparahan,
    kombinasi_valid,
)
from terra.core.errors import (
    DilarangAkses,
    KonflikStatus,
    TidakDitemukan,
    ValidasiDomain,
)
from terra.core.ids import PREFIX_PENAWARAN, PREFIX_PERMINTAAN, buat_id

from .jendela_simpan import apakah_mendesak, hitung_sisa_jendela
from .ports import PortKlasifikasi, PortPencocokan, PortPengguna
from .repository import ListingsRepository
from .schemas import PenawaranResponse, PermintaanResponse


class ListingsService:
    def __init__(
        self,
        conn: AsyncConnection,
        repo: ListingsRepository,
        klasifikasi: PortKlasifikasi,
        pengguna: PortPengguna,
        pencocokan: PortPencocokan,
    ) -> None:
        self._conn = conn
        self._repo = repo
        self._klasifikasi = klasifikasi
        self._pengguna = pengguna
        self._pencocokan = pencocokan

    # -- farmer offers -----------------------------------------------------
    async def buat_penawaran(
        self,
        *,
        id_petani: str,
        id_klasifikasi: str | None,
        komoditas: Komoditas | None,
        pemicu: Pemicu | None,
        jenis_kondisi: list[KondisiKode] | None,
        tingkat_keparahan: TingkatKeparahan | None,
        citra: list[Citra],
        volume: float,
        lama_sejak_panen: int | None,
        kondisi_penyimpanan: KondisiPenyimpanan | None,
        koordinat: Koordinat | None,
    ) -> PenawaranResponse:
        metode = MetodeKlasifikasi.manual_dilaporkan_sendiri
        keyakinan: float | None = None

        if id_klasifikasi:
            hasil = await self._klasifikasi.ambil(id_klasifikasi)
            if hasil is None:
                raise TidakDitemukan(
                    f"Klasifikasi {id_klasifikasi} tidak ditemukan."
                )
            pemilik = await self._klasifikasi.pemilik(id_klasifikasi)
            if pemilik is not None and pemilik != id_petani:
                raise DilarangAkses("Klasifikasi ini milik pengguna lain.")

            # PRD B-06: a below-threshold result must not silently become a
            # published listing. The farmer retakes the photo or uses the
            # manual path -- both of which produce a classification that is
            # allowed through here.
            if hasil.butuh_konfirmasi_manual:
                raise KonflikStatus(
                    "Keyakinan klasifikasi di bawah ambang batas. Ambil ulang foto "
                    "atau tetapkan kondisi lewat /klasifikasi/manual sebelum membuat "
                    "penawaran (B-06).",
                    detail={"id_klasifikasi": id_klasifikasi},
                )

            komoditas = hasil.komoditas
            pemicu = hasil.pemicu
            jenis_kondisi = hasil.jenis_kondisi
            tingkat_keparahan = hasil.tingkat_keparahan
            metode = hasil.metode_klasifikasi
            keyakinan = hasil.skor_keyakinan
            citra = citra or hasil.citra

        assert komoditas and pemicu and jenis_kondisi and tingkat_keparahan

        if not kombinasi_valid(komoditas, pemicu):
            raise ValidasiDomain(
                "Sayuran daun hanya didukung untuk skenario kelebihan pasokan (B-03)."
            )

        if koordinat is None:
            profil = await self._pengguna.ambil(id_petani)
            if profil is None:
                raise ValidasiDomain(
                    "Koordinat penawaran wajib diisi karena lokasi terdaftar "
                    "tidak tersedia."
                )
            koordinat = profil.koordinat

        sisa = hitung_sisa_jendela(
            komoditas=komoditas,
            lama_sejak_panen=lama_sejak_panen,
            kondisi_penyimpanan=kondisi_penyimpanan,
            tingkat_keparahan=tingkat_keparahan,
        )
        mendesak = apakah_mendesak(sisa)

        id_penawaran = buat_id(PREFIX_PENAWARAN)
        await self._repo.simpan_penawaran(
            id_penawaran=id_penawaran,
            id_petani=id_petani,
            id_klasifikasi=id_klasifikasi,
            pemicu=pemicu,
            komoditas=komoditas,
            citra=citra,
            jenis_kondisi=jenis_kondisi,
            tingkat_keparahan=tingkat_keparahan,
            skor_keyakinan=keyakinan,
            metode_klasifikasi=metode,
            volume=volume,
            lama_sejak_panen=lama_sejak_panen,
            kondisi_penyimpanan=kondisi_penyimpanan,
            sisa_jendela_hari=sisa,
            mendesak=mendesak,
            koordinat=koordinat,
        )

        penawaran = await self._ambil_atau_gagal(id_penawaran)

        await events.catat(
            self._conn,
            events.JenisPeristiwa.offer_created,
            id_pengguna=id_petani,
            id_penawaran=id_penawaran,
            komoditas=komoditas.value,
            volume=volume,
            mendesak=mendesak,
        )

        # PRD E-02: check this offer against every active buyer demand. The
        # matching module decides what counts as a match and notifies from
        # there; listings only knows a number came back.
        jumlah_cocok = await self._pencocokan.pindai_permintaan_aktif(penawaran)
        if jumlah_cocok:
            await self._repo.ubah_status_penawaran(
                id_penawaran, StatusPenawaran.dicocokkan
            )
            penawaran = await self._ambil_atau_gagal(id_penawaran)

        return self._ke_response(penawaran, jumlah_cocok)

    async def penawaran(self, id_penawaran: str) -> PenawaranResponse:
        return self._ke_response(await self._ambil_atau_gagal(id_penawaran))

    async def daftar_penawaran(
        self,
        *,
        id_petani: str | None = None,
        status: StatusPenawaran | None = None,
        komoditas: Komoditas | None = None,
    ) -> list[PenawaranResponse]:
        daftar = await self._repo.daftar_penawaran(
            id_petani=id_petani, status=status, komoditas=komoditas
        )
        return [self._ke_response(p) for p in daftar]

    async def tandai_tersalurkan(
        self, id_penawaran: str, id_petani: str
    ) -> PenawaranResponse:
        penawaran = await self._ambil_atau_gagal(id_penawaran)
        if penawaran.id_petani != id_petani:
            raise DilarangAkses("Penawaran ini milik petani lain.")
        await self._repo.ubah_status_penawaran(
            id_penawaran, StatusPenawaran.tersalurkan
        )
        return self._ke_response(await self._ambil_atau_gagal(id_penawaran))

    # -- buyer demands -----------------------------------------------------
    async def buat_permintaan(
        self,
        *,
        id_pembeli: str,
        jenis_usaha: JenisUsaha | None,
        komoditas_dicari: list[Komoditas],
        kondisi_diterima: list[KondisiKode],
        keparahan_maksimal: TingkatKeparahan,
        volume_minimum: float,
        volume_dibutuhkan: float,
        radius_maksimal: int,
        rentang_harga: RentangHarga,
        koordinat: Koordinat | None,
        berlaku_hingga: datetime | None,
    ) -> PermintaanResponse:
        profil = await self._pengguna.ambil(id_pembeli)

        if jenis_usaha is None:
            jenis_usaha = profil.jenis_usaha if profil else None
        if jenis_usaha is None:
            raise ValidasiDomain(
                "Jenis usaha tidak diketahui. Lengkapi profil pembeli (A-03)."
            )

        if koordinat is None:
            if profil is None:
                raise ValidasiDomain(
                    "Koordinat permintaan wajib diisi karena lokasi terdaftar "
                    "tidak tersedia."
                )
            koordinat = profil.koordinat

        if volume_minimum > volume_dibutuhkan:
            raise ValidasiDomain(
                "volume_minimum tidak boleh melebihi volume_dibutuhkan."
            )

        id_permintaan = buat_id(PREFIX_PERMINTAAN)
        await self._repo.simpan_permintaan(
            id_permintaan=id_permintaan,
            id_pembeli=id_pembeli,
            jenis_usaha=jenis_usaha,
            komoditas_dicari=komoditas_dicari,
            kondisi_diterima=kondisi_diterima,
            keparahan_maksimal=keparahan_maksimal,
            volume_minimum=volume_minimum,
            volume_dibutuhkan=volume_dibutuhkan,
            radius_maksimal=radius_maksimal,
            rentang_harga=rentang_harga,
            koordinat=koordinat,
            waktu_kedaluwarsa=berlaku_hingga,
        )

        await events.catat(
            self._conn,
            events.JenisPeristiwa.demand_created,
            id_pengguna=id_pembeli,
            id_permintaan=id_permintaan,
            komoditas=[k.value for k in komoditas_dicari],
        )

        permintaan = await self._repo.ambil_permintaan(id_permintaan)
        assert permintaan is not None
        return PermintaanResponse(**permintaan.model_dump())

    async def daftar_permintaan_pembeli(
        self, id_pembeli: str
    ) -> list[PermintaanResponse]:
        daftar = await self._repo.daftar_permintaan_pembeli(id_pembeli)
        return [PermintaanResponse(**p.model_dump()) for p in daftar]

    async def tutup_permintaan(
        self, id_permintaan: str, id_pembeli: str
    ) -> PermintaanResponse:
        """PRD E-04: manual close."""
        permintaan = await self._repo.ambil_permintaan(id_permintaan)
        if permintaan is None:
            raise TidakDitemukan(f"Permintaan {id_permintaan} tidak ditemukan.")
        if permintaan.id_pembeli != id_pembeli:
            raise DilarangAkses("Permintaan ini milik pembeli lain.")
        await self._repo.ubah_status_permintaan(
            id_permintaan, StatusPermintaan.terpenuhi
        )
        diperbarui = await self._repo.ambil_permintaan(id_permintaan)
        assert diperbarui is not None
        return PermintaanResponse(**diperbarui.model_dump())

    # -- published to other modules ---------------------------------------
    async def ambil_penawaran(self, id_penawaran: str) -> RingkasanPenawaran | None:
        return await self._repo.ambil_penawaran(id_penawaran)

    async def daftar_permintaan_aktif(
        self, komoditas: Komoditas | None = None
    ) -> list[RingkasanPermintaan]:
        return await self._repo.daftar_permintaan_aktif(komoditas)

    async def ambil_permintaan(
        self, id_permintaan: str
    ) -> RingkasanPermintaan | None:
        return await self._repo.ambil_permintaan(id_permintaan)

    async def daftar_penawaran_petani(
        self, id_petani: str
    ) -> list[RingkasanPenawaran]:
        return await self._repo.daftar_penawaran(id_petani=id_petani, batas=500)

    async def daftar_penawaran_aktif(self) -> list[RingkasanPenawaran]:
        return await self._repo.daftar_penawaran(
            status=StatusPenawaran.baru, batas=200
        )

    # -- internals ---------------------------------------------------------
    async def _ambil_atau_gagal(self, id_penawaran: str) -> RingkasanPenawaran:
        penawaran = await self._repo.ambil_penawaran(id_penawaran)
        if penawaran is None:
            raise TidakDitemukan(f"Penawaran {id_penawaran} tidak ditemukan.")
        return penawaran

    def _ke_response(
        self, penawaran: RingkasanPenawaran, jumlah_cocok: int = 0
    ) -> PenawaranResponse:
        return PenawaranResponse(
            **penawaran.model_dump(),
            dilaporkan_sendiri=(
                penawaran.metode_klasifikasi
                is MetodeKlasifikasi.manual_dilaporkan_sendiri
            ),
            keterangan_jendela=self._keterangan_jendela(penawaran),
            jumlah_permintaan_cocok=jumlah_cocok,
        )

    def _keterangan_jendela(self, penawaran: RingkasanPenawaran) -> str:
        if penawaran.sisa_jendela_hari is None:
            return (
                "Sisa umur simpan belum dapat diperkirakan -- isi lama sejak "
                "panen dan kondisi penyimpanan untuk mengaktifkan penanda mendesak."
            )
        if penawaran.mendesak:
            return (
                f"Perkiraan sisa {penawaran.sisa_jendela_hari} hari layak salur. "
                "Ditandai mendesak."
            )
        return f"Perkiraan sisa {penawaran.sisa_jendela_hari} hari layak salur."
