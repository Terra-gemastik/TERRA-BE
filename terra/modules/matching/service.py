"""Matching logic -- PRD Epics D (forward) and E (reverse).

Both directions run the same filter and the same score. The difference is who
starts it: a farmer asking "who wants this?" (forward) or a new offer being
checked against standing demand (reverse).
"""

from __future__ import annotations

import urllib.parse
from collections import Counter

from psycopg import AsyncConnection

from terra.core import events
from terra.core.config import get_settings
from terra.core.domain import (
    JenisUsaha,
    KetersediaanPembeli,
    RingkasanPenawaran,
    RingkasanPermintaan,
)
from terra.core.errors import TidakDitemukan
from terra.core.geo import jarak_haversine
from terra.core.ids import PREFIX_KECOCOKAN, buat_id

from . import osm
from .pencocok import nilai, saring
from .ports import PortListing, PortNotifikasi, PortPengguna, PortReputasi
from .repository import KecocokanRepository, TempatRepository
from .schemas import (
    HasilPencocokanResponse,
    KecocokanTercatat,
    PembeliCocok,
    TempatPenyaluranResponse,
    TempatSekitar,
)


class MatchingService:
    def __init__(
        self,
        conn: AsyncConnection,
        repo: KecocokanRepository,
        listing: PortListing,
        pengguna: PortPengguna,
        reputasi: PortReputasi,
        notifikasi: PortNotifikasi,
        tempat: TempatRepository | None = None,
    ) -> None:
        self._conn = conn
        self._repo = repo
        self._tempat = tempat or TempatRepository(conn)
        self._listing = listing
        self._pengguna = pengguna
        self._reputasi = reputasi
        self._notifikasi = notifikasi

    # -- forward flow (Epic D) --------------------------------------------
    async def cari_pembeli(self, id_penawaran: str) -> HasilPencocokanResponse:
        penawaran = await self._listing.ambil_penawaran(id_penawaran)
        if penawaran is None:
            raise TidakDitemukan(f"Penawaran {id_penawaran} tidak ditemukan.")

        kandidat = await self._listing.daftar_permintaan_aktif(penawaran.komoditas)
        lolos, ditolak = self._evaluasi(penawaran, kandidat)

        # Batch the two cross-module reads rather than querying per candidate.
        id_pembeli = [permintaan.id_pembeli for permintaan, _, _ in lolos]
        profil = await self._pengguna.ambil_banyak(id_pembeli)
        reputasi = await self._reputasi.ringkasan_banyak(id_pembeli)

        pembeli: list[PembeliCocok] = []
        for permintaan, jarak_km, penilaian in lolos:
            p = profil.get(permintaan.id_pembeli)
            pembeli.append(
                PembeliCocok(
                    id_permintaan=permintaan.id_permintaan,
                    id_pembeli=permintaan.id_pembeli,
                    nama=p.nama if p else "(profil tidak tersedia)",
                    nama_usaha=p.nama_usaha if p else None,
                    jenis_usaha=permintaan.jenis_usaha,
                    alamat_umum=p.alamat_umum if p else None,
                    jarak_km=round(jarak_km, 2),
                    skor_relevansi=penilaian.skor,
                    alasan=penilaian.sebagai_alasan(
                        round(jarak_km, 2), permintaan.radius_maksimal
                    ),
                    volume_dibutuhkan=permintaan.volume_dibutuhkan,
                    volume_minimum=permintaan.volume_minimum,
                    keparahan_maksimal=permintaan.keparahan_maksimal,
                    rentang_harga=permintaan.rentang_harga,
                    reputasi=reputasi.get(permintaan.id_pembeli),
                    tautan_whatsapp=self._tautan_whatsapp(
                        p.nomor_whatsapp if p else None, penawaran
                    ),
                )
            )

        # PRD D-03: relevance first, proximity as the tiebreaker.
        pembeli.sort(key=lambda b: (-b.skor_relevansi, b.jarak_km))

        await events.catat(
            self._conn,
            events.JenisPeristiwa.match_found if pembeli else events.JenisPeristiwa.match_empty,
            id_pengguna=penawaran.id_petani,
            id_penawaran=id_penawaran,
            jumlah=len(pembeli),
            arah="maju",
        )

        return HasilPencocokanResponse(
            id_penawaran=id_penawaran,
            komoditas=penawaran.komoditas,
            jumlah_cocok=len(pembeli),
            pembeli=pembeli,
            pesan=self._pesan(len(pembeli), len(kandidat), ditolak),
            ringkasan_penyaringan=dict(ditolak),
        )

    # -- reverse flow (Epic E) --------------------------------------------
    async def pindai_permintaan_aktif(self, penawaran: RingkasanPenawaran) -> int:
        """PRD E-02/E-03: check a new offer against all active demand.

        Called by `listings` when an offer is published. Records each match
        and notifies the buyer. Returns how many buyers were matched.
        """
        kandidat = await self._listing.daftar_permintaan_aktif(penawaran.komoditas)
        lolos, _ = self._evaluasi(penawaran, kandidat)

        # Two statements for the whole scan rather than two per match.
        #
        # This runs inside `POST /penawaran`. Writing one row at a time cost a
        # network round trip per matched buyer, and against a managed Postgres
        # in another region that was enough to push publishing past the
        # platform's 10s function timeout once a commodity had a handful of
        # active demands -- a 504 on the single most important action in the
        # product. The matching logic below is unchanged; only the number of
        # round trips is.
        baris = [
            {
                "id_kecocokan": buat_id(PREFIX_KECOCOKAN),
                "id_penawaran": penawaran.id_penawaran,
                "id_permintaan": permintaan.id_permintaan,
                "id_pembeli": permintaan.id_pembeli,
                "arah": "balik",
                "jarak_km": round(jarak_km, 2),
                "skor_relevansi": penilaian.skor,
                "alasan": penilaian.sebagai_alasan(
                    round(jarak_km, 2), permintaan.radius_maksimal
                ),
            }
            for permintaan, jarak_km, penilaian in lolos
        ]

        # Only pairings that were genuinely new come back; anything already
        # recorded is skipped by ON CONFLICT, which is what keeps a buyer from
        # being notified twice for the same offer.
        baru = await self._repo.simpan_banyak(baris)

        kiriman = [
            {
                "id_penerima": permintaan.id_pembeli,
                "penawaran": penawaran,
                "permintaan": permintaan,
                "jarak_km": round(jarak_km, 2),
            }
            for permintaan, jarak_km, _ in lolos
            if permintaan.id_permintaan in baru
        ]
        jumlah_baru = await self._notifikasi.kirim_kecocokan_banyak(kiriman)

        await events.catat(
            self._conn,
            events.JenisPeristiwa.match_found if jumlah_baru else events.JenisPeristiwa.match_empty,
            id_pengguna=penawaran.id_petani,
            id_penawaran=penawaran.id_penawaran,
            jumlah=jumlah_baru,
            arah="balik",
        )
        return jumlah_baru

    # -- published to other modules ---------------------------------------
    async def ketersediaan_pembeli(
        self,
        penawaran: RingkasanPenawaran,
        jenis_usaha: list[JenisUsaha],
    ) -> KetersediaanPembeli:
        """PRD C-03 support: is there a buyer for this recommendation nearby?

        `jenis_usaha` narrows to the business types the recommended option
        routes to (a compost producer is not a lead for a tomato-paste
        option). An empty list means the option needs no buyer at all.
        """
        if not jenis_usaha:
            return KetersediaanPembeli()

        kandidat = await self._listing.daftar_permintaan_aktif(penawaran.komoditas)
        relevan = [p for p in kandidat if p.jenis_usaha in jenis_usaha]
        lolos, _ = self._evaluasi(penawaran, relevan)

        if not lolos:
            return KetersediaanPembeli()

        return KetersediaanPembeli(
            ada=True,
            jumlah=len(lolos),
            jarak_terdekat_km=round(min(jarak for _, jarak, _ in lolos), 2),
        )

    # -- open-data venue directory ----------------------------------------
    async def tempat_penyaluran(
        self, id_penawaran: str, radius_km: int | None = None
    ) -> TempatPenyaluranResponse:
        """Nearby places that could take this harvest, from open data.

        The answer to "nobody is registered near me, now what?". Kept apart
        from `cari_pembeli` on purpose: those are buyers who posted a demand,
        these are only locations that exist. Nothing here has agreed to buy
        anything, so no price, no reputation and no contact is returned, and
        every row is marked unverified.

        COVERAGE IS FETCHED, NOT SHIPPED
            The first time anyone asks about an area, it is looked up on
            OpenStreetMap and stored; afterwards it is served from the
            database. An earlier version read a file generated once for one
            region, so a farmer outside it saw an empty screen at any radius.

            If OpenStreetMap is unreachable the lookup is skipped and whatever
            is already stored is returned -- an optional screen must not be
            able to break on someone else's outage.
        """
        penawaran = await self._listing.ambil_penawaran(id_penawaran)
        if penawaran is None:
            raise TidakDitemukan(f"Penawaran {id_penawaran} tidak ditemukan.")

        radius = radius_km or get_settings().default_radius_km
        lat = penawaran.koordinat.latitude
        lon = penawaran.koordinat.longitude

        baru_terindeks = 0
        if not await self._tempat.wilayah_sudah_diindeks(lat, lon, radius):
            ditemukan = await osm.cari_tempat(lat, lon, radius)
            if ditemukan is not None:
                # Only mark the area indexed when the lookup actually
                # succeeded. An empty result is a real answer and worth
                # remembering; a timeout or a rate limit is not, and recording
                # it would blacklist the area permanently.
                if ditemukan:
                    baru_terindeks = await self._tempat.simpan_banyak(ditemukan)
                await self._tempat.catat_wilayah(
                    id_wilayah=f"w_{lat:.2f}_{lon:.2f}_{radius}",
                    lat=lat,
                    lon=lon,
                    radius_km=radius,
                    jumlah=len(ditemukan),
                )

        baris = await self._tempat.sekitar(lat, lon, radius)
        dekat = [
            TempatSekitar(
                id=b["id_tempat"],
                nama=b["nama"],
                jenis_usaha=JenisUsaha(b["jenis_usaha"]),
                jarak_km=round(b["jarak_km"], 2),
                status_verifikasi=b["status_verifikasi"],
                keterangan=self._keterangan_tempat(
                    JenisUsaha(b["jenis_usaha"]), b["status_verifikasi"]
                ),
            )
            for b in baris
        ]

        return TempatPenyaluranResponse(
            id_penawaran=id_penawaran,
            radius_km=radius,
            jumlah=len(dekat),
            tempat=dekat,
            pesan=self._pesan_tempat(len(dekat), radius, baru_terindeks),
            atribusi=osm.ATRIBUSI,
            lisensi=osm.LISENSI,
        )

    def _keterangan_tempat(self, jenis_usaha: JenisUsaha, status: str) -> str:
        """Say plainly what this is and, just as plainly, what it is not."""
        jenis = {
            JenisUsaha.pengolah_pangan: "Pengolah pangan",
            JenisUsaha.peternak: "Peternak",
            JenisUsaha.produsen_kompos: "Produsen kompos",
            JenisUsaha.lainnya: "Pasar atau tempat penampungan",
        }[jenis_usaha]

        if status == "dari_sumber_terbuka":
            return (
                f"{jenis}. Dari peta terbuka, belum diverifikasi tim dan belum "
                "tentu menerima hasil panen -- hubungi atau datangi dulu."
            )
        return f"{jenis}. Sudah diverifikasi tim."

    def _pesan_tempat(self, jumlah: int, radius: int, baru: int) -> str:
        if jumlah:
            tambahan = f" {baru} di antaranya baru diindeks." if baru else ""
            return (
                f"{jumlah} tempat dalam radius {radius} km, diurutkan dari yang "
                f"terdekat.{tambahan} Ini bukan pembeli terdaftar -- belum ada "
                "yang menyatakan mau membeli."
            )
        return (
            f"Tidak ada tempat terbuka yang tercatat dalam radius {radius} km "
            "di sekitar Anda. Coba bagikan kartu penawaran ke grup "
            "WhatsApp/Facebook sebagai alternatif."
        )

    async def kecocokan_penawaran(self, id_penawaran: str) -> list[KecocokanTercatat]:
        return [self._ke_tercatat(b) for b in await self._repo.daftar_untuk_penawaran(id_penawaran)]

    async def kecocokan_pembeli(self, id_pembeli: str) -> list[KecocokanTercatat]:
        return [self._ke_tercatat(b) for b in await self._repo.daftar_untuk_pembeli(id_pembeli)]

    # -- internals ---------------------------------------------------------
    def _evaluasi(
        self,
        penawaran: RingkasanPenawaran,
        kandidat: list[RingkasanPermintaan],
    ) -> tuple[list[tuple[RingkasanPermintaan, float, object]], Counter]:
        """Filter and score candidates. Shared by both directions."""
        lolos: list[tuple[RingkasanPermintaan, float, object]] = []
        ditolak: Counter = Counter()

        for permintaan in kandidat:
            jarak_km = jarak_haversine(
                penawaran.koordinat.latitude,
                penawaran.koordinat.longitude,
                permintaan.koordinat.latitude,
                permintaan.koordinat.longitude,
            )
            alasan_gagal = saring(penawaran, permintaan, jarak_km)
            if alasan_gagal:
                ditolak[alasan_gagal] += 1
                continue
            lolos.append((permintaan, jarak_km, nilai(penawaran, permintaan, jarak_km)))

        lolos.sort(key=lambda baris: (-baris[2].skor, baris[1]))
        return lolos, ditolak

    def _pesan(self, jumlah: int, kandidat: int, ditolak: Counter) -> str:
        """PRD D acceptance: never an unexplained empty list."""
        if jumlah:
            return f"{jumlah} pembeli cocok ditemukan, diurutkan dari yang paling relevan."
        if kandidat == 0:
            return (
                "Belum ada pembeli yang memasang permintaan aktif untuk komoditas "
                "ini. Bagikan kartu penawaran ke grup WhatsApp/Facebook sebagai "
                "alternatif."
            )
        rincian = ", ".join(f"{jumlah_}× {alasan}" for alasan, jumlah_ in ditolak.most_common())
        return (
            f"Tidak ada pembeli yang cocok saat ini. Dari {kandidat} permintaan "
            f"aktif untuk komoditas ini, semuanya tersaring: {rincian}."
        )

    def _tautan_whatsapp(
        self, nomor: str | None, penawaran: RingkasanPenawaran
    ) -> str | None:
        """PRD D-06: contact the buyer in the channel farmers already use."""
        if not nomor:
            return None
        pesan = (
            f"Halo, saya punya {penawaran.volume:g} kg {penawaran.komoditas.value} "
            f"({penawaran.tingkat_keparahan.value.replace('_', ' ')}) "
            f"lewat aplikasi Terra. Kode penawaran: {penawaran.id_penawaran}."
        )
        return f"https://wa.me/{nomor}?text={urllib.parse.quote(pesan)}"

    def _ke_tercatat(self, baris: dict) -> KecocokanTercatat:
        return KecocokanTercatat(
            id_kecocokan=baris["id_kecocokan"],
            id_penawaran=baris["id_penawaran"],
            id_permintaan=baris["id_permintaan"],
            arah=baris["arah"],
            jarak_km=baris["jarak_km"],
            skor_relevansi=baris["skor_relevansi"],
            alasan=baris["alasan"],
            waktu_dibuat=baris["waktu_dibuat"].isoformat(),
        )
