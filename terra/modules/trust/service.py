"""Trust logic -- PRD Epic F."""

from __future__ import annotations

from psycopg import AsyncConnection

from terra.core import events
from terra.core.domain import (
    Citra,
    KondisiKode,
    Peran,
    RingkasanPenawaran,
    RingkasanReputasi,
    RingkasanTransaksi,
    StatusLaporan,
    StatusTransaksi,
)
from terra.core.errors import DilarangAkses, KonflikStatus, TidakDitemukan
from terra.core.ids import PREFIX_LAPORAN, PREFIX_TRANSAKSI, buat_id

from .ports import PortPenawaran, PortPengguna
from .repository import TrustRepository
from .reputasi import hitung
from .schemas import LaporanResponse


class TrustService:
    def __init__(
        self,
        conn: AsyncConnection,
        repo: TrustRepository,
        pengguna: PortPengguna,
        penawaran: PortPenawaran,
    ) -> None:
        self._conn = conn
        self._repo = repo
        self._pengguna = pengguna
        self._penawaran = penawaran

    # -- transactions ------------------------------------------------------
    async def buat_transaksi(
        self,
        *,
        id_petani: str,
        id_pembeli: str,
        id_penawaran: str,
        volume: float,
        nilai_total: float,
    ) -> RingkasanTransaksi:
        penawaran = await self._ambil_penawaran(id_penawaran)
        if penawaran is None:
            raise TidakDitemukan(f"Penawaran {id_penawaran} tidak ditemukan.")
        if penawaran.id_petani != id_petani:
            raise DilarangAkses("Hanya pemilik penawaran yang dapat mencatat transaksi.")

        id_transaksi = buat_id(PREFIX_TRANSAKSI)
        await self._repo.buat_transaksi(
            id_transaksi=id_transaksi,
            id_penawaran=id_penawaran,
            id_petani=id_petani,
            id_pembeli=id_pembeli,
            komoditas=penawaran.komoditas,
            volume=volume,
            nilai_total=nilai_total,
        )

        await self._segarkan(id_petani)
        await self._segarkan(id_pembeli)

        transaksi = await self._repo.ambil_transaksi(id_transaksi)
        assert transaksi is not None
        return transaksi

    async def selesaikan(
        self,
        *,
        id_transaksi: str,
        id_pengguna: str,
        rating_untuk_petani: int | None,
        rating_untuk_pembeli: int | None,
        nilai_total: float | None,
    ) -> RingkasanTransaksi:
        transaksi = await self._ambil_transaksi(id_transaksi, id_pengguna)
        if transaksi.status is not StatusTransaksi.disepakati:
            raise KonflikStatus(
                f"Transaksi sudah berstatus {transaksi.status.value}, tidak dapat diselesaikan lagi."
            )

        await self._repo.selesaikan_transaksi(
            id_transaksi=id_transaksi,
            rating_untuk_petani=rating_untuk_petani,
            rating_untuk_pembeli=rating_untuk_pembeli,
            nilai_total=nilai_total,
        )

        await self._segarkan(transaksi.id_petani)
        await self._segarkan(transaksi.id_pembeli)

        await events.catat(
            self._conn,
            events.JenisPeristiwa.transaction_completed,
            id_pengguna=id_pengguna,
            id_transaksi=id_transaksi,
            nilai_total=nilai_total if nilai_total is not None else transaksi.nilai_total,
            volume=transaksi.volume,
        )

        diperbarui = await self._repo.ambil_transaksi(id_transaksi)
        assert diperbarui is not None
        return diperbarui

    async def batalkan(
        self, *, id_transaksi: str, id_pengguna: str
    ) -> RingkasanTransaksi:
        """PRD F-06: cancellation-after-agreement is tracked, on both sides.

        The interview finding was that buyers pulling verbally-agreed orders
        is itself a reliability problem, so this is recorded against whoever
        cancelled -- not silently absorbed by the farmer.
        """
        transaksi = await self._ambil_transaksi(id_transaksi, id_pengguna)
        if transaksi.status is not StatusTransaksi.disepakati:
            raise KonflikStatus(
                f"Transaksi berstatus {transaksi.status.value} tidak dapat dibatalkan."
            )

        status = (
            StatusTransaksi.dibatalkan_pembeli
            if id_pengguna == transaksi.id_pembeli
            else StatusTransaksi.dibatalkan_petani
        )
        await self._repo.batalkan_transaksi(id_transaksi, status)

        await self._segarkan(transaksi.id_petani)
        await self._segarkan(transaksi.id_pembeli)

        diperbarui = await self._repo.ambil_transaksi(id_transaksi)
        assert diperbarui is not None
        return diperbarui

    async def riwayat_transaksi(self, id_pengguna: str) -> list[RingkasanTransaksi]:
        return await self._repo.daftar_transaksi(id_pengguna)

    # -- mismatch reports (F-04, F-05) ------------------------------------
    async def laporkan_ketidaksesuaian(
        self,
        *,
        id_transaksi: str,
        id_pelapor: str,
        kondisi_ditemukan: list[KondisiKode],
        catatan: str | None,
        foto_pembanding: list[Citra],
    ) -> LaporanResponse:
        transaksi = await self._ambil_transaksi(id_transaksi, id_pelapor)

        # Whoever did not file it is the subject. In practice this is the
        # buyer reporting the farmer (F-04), but the table is symmetric so
        # the reverse works without a schema change.
        id_terlapor = (
            transaksi.id_petani
            if id_pelapor == transaksi.id_pembeli
            else transaksi.id_pembeli
        )

        kondisi_diklaim: list[KondisiKode] = []
        penawaran = await self._ambil_penawaran(transaksi.id_penawaran or "")
        if penawaran is not None:
            kondisi_diklaim = penawaran.jenis_kondisi

        id_laporan = buat_id(PREFIX_LAPORAN)
        await self._repo.buat_laporan(
            id_laporan=id_laporan,
            id_transaksi=id_transaksi,
            id_pelapor=id_pelapor,
            id_terlapor=id_terlapor,
            kondisi_diklaim=kondisi_diklaim,
            kondisi_ditemukan=kondisi_ditemukan,
            catatan=catatan,
            foto_pembanding=[c.model_dump() for c in foto_pembanding],
        )

        await events.catat(
            self._conn,
            events.JenisPeristiwa.mismatch_report_filed,
            id_pengguna=id_pelapor,
            id_laporan=id_laporan,
            id_transaksi=id_transaksi,
            id_terlapor=id_terlapor,
        )

        await self._segarkan(id_terlapor)
        return await self.laporan(id_laporan)

    async def tinjau_laporan(
        self, *, id_laporan: str, status: StatusLaporan
    ) -> LaporanResponse:
        """Confirm or reject a report. Only confirmed reports move a score.

        NO MODERATOR ROLE EXISTS YET. Any authenticated user can call this,
        which is obviously not acceptable beyond the MVP -- context.md puts
        production-grade auth out of scope, and adding a half-built admin role
        would be worse than an honest gap. Whoever adds roles should gate this
        endpoint first.
        """
        laporan = await self._repo.ambil_laporan(id_laporan)
        if laporan is None:
            raise TidakDitemukan(f"Laporan {id_laporan} tidak ditemukan.")

        await self._repo.ubah_status_laporan(id_laporan, status)
        await self._segarkan(laporan["id_terlapor"])
        return await self.laporan(id_laporan)

    async def laporan(self, id_laporan: str) -> LaporanResponse:
        baris = await self._repo.ambil_laporan(id_laporan)
        if baris is None:
            raise TidakDitemukan(f"Laporan {id_laporan} tidak ditemukan.")
        return self._ke_laporan(baris)

    async def daftar_laporan(self, id_terlapor: str) -> list[LaporanResponse]:
        return [self._ke_laporan(b) for b in await self._repo.daftar_laporan(id_terlapor)]

    # -- published to other modules ---------------------------------------
    async def ringkasan(self, id_pengguna: str) -> RingkasanReputasi | None:
        peran = await self._peran(id_pengguna)
        if peran is None:
            return None
        mentah = await self._repo.hitungan_mentah(id_pengguna, peran)
        return hitung(id_pengguna, peran, mentah)

    async def ringkasan_banyak(self, ids: list[str]) -> dict[str, RingkasanReputasi]:
        """Reputation for many users at once.

        Called by forward matching to show each candidate buyer's standing
        (D-05/F-07). Looping `ringkasan()` here cost two round trips per buyer
        and made a read-only endpoint scale with the number of matches; the
        repository now aggregates everyone in a fixed number of statements.
        """
        unik = list(dict.fromkeys(ids))
        if not unik:
            return {}

        # One query for every role, not one per user.
        profil = await self._pengguna.ambil_banyak(unik)
        peran_per_id: dict[str, Peran] = {
            i: p.peran for i, p in profil.items() if p is not None
        }
        # Anyone onboarding could not resolve (deleted account, module absent)
        # falls back to the stored role, which is rare enough to stay per-user.
        for id_pengguna in unik:
            if id_pengguna not in peran_per_id:
                peran = await self._repo.peran_tersimpan(id_pengguna)
                if peran is not None:
                    peran_per_id[id_pengguna] = peran
        if not peran_per_id:
            return {}

        mentah = await self._repo.hitungan_mentah_banyak(peran_per_id)
        return {
            id_pengguna: hitung(id_pengguna, peran, mentah[id_pengguna])
            for id_pengguna, peran in peran_per_id.items()
        }

    # -- internals ---------------------------------------------------------
    async def _segarkan(self, id_pengguna: str) -> None:
        ringkasan = await self.ringkasan(id_pengguna)
        if ringkasan is not None:
            await self._repo.simpan_reputasi(ringkasan)

    async def _peran(self, id_pengguna: str) -> Peran | None:
        profil = await self._pengguna.ambil(id_pengguna)
        if profil is not None:
            return profil.peran
        return await self._repo.peran_tersimpan(id_pengguna)

    async def _ambil_transaksi(
        self, id_transaksi: str, id_pengguna: str
    ) -> RingkasanTransaksi:
        transaksi = await self._repo.ambil_transaksi(id_transaksi)
        if transaksi is None:
            raise TidakDitemukan(f"Transaksi {id_transaksi} tidak ditemukan.")
        if id_pengguna not in (transaksi.id_petani, transaksi.id_pembeli):
            raise DilarangAkses("Anda bukan pihak dalam transaksi ini.")
        return transaksi

    async def _ambil_penawaran(self, id_penawaran: str) -> RingkasanPenawaran | None:
        if not id_penawaran:
            return None
        return await self._penawaran.ambil_penawaran(id_penawaran)

    def _ke_laporan(self, baris: dict) -> LaporanResponse:
        status = StatusLaporan(baris["status"])
        return LaporanResponse(
            id_laporan=baris["id_laporan"],
            id_transaksi=baris["id_transaksi"],
            id_pelapor=baris["id_pelapor"],
            id_terlapor=baris["id_terlapor"],
            kondisi_diklaim=[KondisiKode(k) for k in baris["kondisi_diklaim"]],
            kondisi_ditemukan=[KondisiKode(k) for k in baris["kondisi_ditemukan"]],
            catatan=baris["catatan"],
            foto_pembanding=[Citra(**c) for c in (baris["foto_pembanding"] or [])],
            status=status,
            waktu_dibuat=baris["waktu_dibuat"].isoformat(),
            keterangan_dampak=self._dampak(status),
        )

    def _dampak(self, status: StatusLaporan) -> str:
        if status is StatusLaporan.terkonfirmasi:
            return (
                "Laporan terkonfirmasi -- tingkat akurasi deskripsi pihak terlapor "
                "turun (F-05)."
            )
        if status is StatusLaporan.ditolak:
            return "Laporan ditolak -- tidak memengaruhi skor."
        return (
            "Laporan menunggu peninjauan -- belum memengaruhi skor, tapi sudah "
            "tercatat pada profil."
        )
