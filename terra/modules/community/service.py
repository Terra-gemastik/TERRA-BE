"""Community logic -- PRD Epic G."""

from __future__ import annotations

from psycopg import AsyncConnection

from terra.core import events
from terra.core.config import get_settings
from terra.core.domain import (
    LABEL_KEPARAHAN,
    LABEL_KONDISI,
    MetodeKlasifikasi,
    RingkasanPenawaran,
)
from terra.core.errors import TidakDitemukan
from terra.core.ids import PREFIX_POS, buat_id

from .ports import PortListing, PortPengguna
from .repository import KomunitasRepository
from .schemas import (
    KartuBerbagi,
    PapanKomunitasResponse,
    PenawaranRingkasPapan,
    PosKomunitas,
)


class CommunityService:
    def __init__(
        self,
        conn: AsyncConnection,
        repo: KomunitasRepository,
        listing: PortListing,
        pengguna: PortPengguna,
    ) -> None:
        self._conn = conn
        self._repo = repo
        self._listing = listing
        self._pengguna = pengguna
        self._pengaturan = get_settings()

    # -- share cards (G-01, G-02) -----------------------------------------
    async def kartu(self, id_penawaran: str) -> KartuBerbagi:
        penawaran = await self._listing.ambil_penawaran(id_penawaran)
        if penawaran is None:
            raise TidakDitemukan(f"Penawaran {id_penawaran} tidak ditemukan.")

        petani = await self._pengguna.ambil(penawaran.id_petani)
        lokasi = self._lokasi_umum(penawaran, petani.alamat_umum if petani else None)
        kondisi = self._teks_kondisi(penawaran)
        dilaporkan_sendiri = (
            penawaran.metode_klasifikasi is MetodeKlasifikasi.manual_dilaporkan_sendiri
        )

        label_verifikasi = (
            "Dilaporkan sendiri oleh petani"
            if dilaporkan_sendiri
            else "Terverifikasi foto oleh sistem"
        )

        judul = f"{penawaran.volume:g} kg {penawaran.komoditas.value} — {lokasi}"
        if penawaran.mendesak:
            judul = "[MENDESAK] " + judul

        tautan = f"{self._pengaturan.app_deep_link_base}/{id_penawaran}"

        ringkasan = f"{kondisi}. {label_verifikasi}."
        if penawaran.sisa_jendela_hari is not None:
            ringkasan += f" Perkiraan sisa {penawaran.sisa_jendela_hari} hari layak salur."

        return KartuBerbagi(
            id_penawaran=id_penawaran,
            judul=judul,
            ringkasan=ringkasan,
            komoditas=penawaran.komoditas,
            volume_kg=penawaran.volume,
            kondisi_terverifikasi=kondisi,
            tingkat_keparahan=penawaran.tingkat_keparahan,
            metode_klasifikasi=penawaran.metode_klasifikasi,
            label_verifikasi=label_verifikasi,
            lokasi_umum=lokasi,
            mendesak=penawaran.mendesak,
            sisa_jendela_hari=penawaran.sisa_jendela_hari,
            url_foto=penawaran.citra[0].url if penawaran.citra else None,
            tautan_dalam_aplikasi=tautan,
            teks_siap_bagikan=self._teks_bagikan(
                penawaran, lokasi, kondisi, label_verifikasi, tautan
            ),
        )

    async def catat_berbagi(self, id_penawaran: str, id_pengguna: str, kanal: str) -> None:
        """PRD §12 `card_shared`. Called by the app after the share sheet closes."""
        await events.catat(
            self._conn,
            events.JenisPeristiwa.card_shared,
            id_pengguna=id_pengguna,
            id_penawaran=id_penawaran,
            kanal=kanal,
        )

    # -- regional board (G-03) --------------------------------------------
    async def papan(self, wilayah: str | None) -> PapanKomunitasResponse:
        penawaran_aktif = await self._listing.daftar_penawaran_aktif()
        profil = await self._pengguna.ambil_banyak(
            [p.id_petani for p in penawaran_aktif]
        )

        baris: list[PenawaranRingkasPapan] = []
        for penawaran in penawaran_aktif:
            p = profil.get(penawaran.id_petani)
            lokasi = self._lokasi_umum(penawaran, p.alamat_umum if p else None)
            # Region filtering matches the farmer's typed address OR the
            # coarse coordinate label.
            #
            # `alamat_umum` is optional at registration, and when it is blank
            # `_lokasi_umum` falls back to "sekitar -6.8, 107.6". Matching only
            # against the typed text made every farmer who skipped that field
            # invisible on a filtered board -- silently excluded from G-03 for
            # leaving an optional field empty. Checking both is the cheap fix;
            # filtering by distance from the viewer would be the better one,
            # and is worth doing once the board has a location to filter from.
            if wilayah and not self._cocok_wilayah(wilayah, lokasi, p):
                continue
            baris.append(
                PenawaranRingkasPapan(
                    id_penawaran=penawaran.id_penawaran,
                    komoditas=penawaran.komoditas,
                    volume_kg=penawaran.volume,
                    kondisi=self._teks_kondisi(penawaran),
                    lokasi_umum=lokasi,
                    mendesak=penawaran.mendesak,
                    dilaporkan_sendiri=(
                        penawaran.metode_klasifikasi
                        is MetodeKlasifikasi.manual_dilaporkan_sendiri
                    ),
                )
            )

        pos = [
            PosKomunitas(
                id_pos=b["id_pos"],
                id_penulis=b["id_penulis"],
                nama_penulis=b.get("nama_penulis"),
                wilayah=b["wilayah"],
                isi=b["isi"],
                waktu_dibuat=b["waktu_dibuat"].isoformat(),
            )
            for b in await self._repo.daftar_pos(wilayah)
        ]

        return PapanKomunitasResponse(
            wilayah=wilayah, penawaran_aktif=baris, pos=pos
        )

    async def buat_pos(
        self, *, id_penulis: str, wilayah: str, isi: str
    ) -> PosKomunitas:
        id_pos = buat_id(PREFIX_POS)
        await self._repo.simpan_pos(
            id_pos=id_pos, id_penulis=id_penulis, wilayah=wilayah, isi=isi
        )
        semua = await self._repo.daftar_pos(wilayah)
        baris = next(b for b in semua if b["id_pos"] == id_pos)
        return PosKomunitas(
            id_pos=baris["id_pos"],
            id_penulis=baris["id_penulis"],
            nama_penulis=baris.get("nama_penulis"),
            wilayah=baris["wilayah"],
            isi=baris["isi"],
            waktu_dibuat=baris["waktu_dibuat"].isoformat(),
        )

    # -- internals ---------------------------------------------------------
    def _cocok_wilayah(self, dicari: str, lokasi: str, profil) -> bool:
        """Does this offer belong to the region being browsed?"""
        cari = dicari.strip().lower()
        if not cari:
            return True
        if cari in lokasi.lower():
            return True
        # A farmer with no typed address still has one on their profile
        # sometimes; check that too before excluding them.
        alamat = (getattr(profil, "alamat_umum", None) or "").lower()
        return bool(alamat) and cari in alamat

    def _lokasi_umum(
        self, penawaran: RingkasanPenawaran, alamat_umum: str | None
    ) -> str:
        """PRD G-01: general location, not the precise pin.

        A card gets shared into open WhatsApp and Facebook groups. Publishing
        a farmer's exact coordinates there is a privacy problem, so the card
        carries the registered general address, or -- if there is none -- a
        coordinate rounded to roughly 10 km.
        """
        if alamat_umum:
            return alamat_umum
        return (
            f"sekitar {penawaran.koordinat.latitude:.1f}, "
            f"{penawaran.koordinat.longitude:.1f}"
        )

    def _teks_kondisi(self, penawaran: RingkasanPenawaran) -> str:
        kondisi = ", ".join(LABEL_KONDISI[k].lower() for k in penawaran.jenis_kondisi)
        keparahan = LABEL_KEPARAHAN[penawaran.tingkat_keparahan]
        return f"{kondisi} ({keparahan})"

    def _teks_bagikan(
        self,
        penawaran: RingkasanPenawaran,
        lokasi: str,
        kondisi: str,
        label_verifikasi: str,
        tautan: str,
    ) -> str:
        baris = [
            f"🌾 {penawaran.volume:g} kg {penawaran.komoditas.value} tersedia — {lokasi}",
            f"Kondisi: {kondisi}",
            f"Status: {label_verifikasi}",
        ]
        if penawaran.mendesak and penawaran.sisa_jendela_hari is not None:
            baris.append(f"⏳ Sisa waktu ± {penawaran.sisa_jendela_hari} hari")
        baris.append(f"Detail: {tautan}")
        return "\n".join(baris)
