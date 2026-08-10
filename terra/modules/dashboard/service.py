"""Impact aggregation -- PRD Epic I.

Aggregation happens in Python over data fetched through ports rather than in
a cross-table SQL query. At demo volumes the cost is irrelevant, and it keeps
the dashboard from breaking when a module it reads from is rewritten.
"""

from __future__ import annotations

from terra.core.domain import (
    Komoditas,
    Peran,
    StatusPenawaran,
    StatusTransaksi,
)

from .ports import PortListing, PortTransaksi
from .schemas import DampakResponse, RincianKomoditas


class DashboardService:
    def __init__(self, transaksi: PortTransaksi, listing: PortListing) -> None:
        self._transaksi = transaksi
        self._listing = listing

    async def dampak(self, id_pengguna: str, peran: Peran) -> DampakResponse:
        riwayat = await self._transaksi.riwayat_transaksi(id_pengguna)
        selesai = [t for t in riwayat if t.status is StatusTransaksi.selesai]
        dibatalkan = [
            t
            for t in riwayat
            if t.status
            in (StatusTransaksi.dibatalkan_pembeli, StatusTransaksi.dibatalkan_petani)
        ]

        nilai = sum(t.nilai_total for t in selesai)
        volume = sum(t.volume for t in selesai)

        per_komoditas: dict[Komoditas, RincianKomoditas] = {}
        for t in selesai:
            baris = per_komoditas.setdefault(
                t.komoditas,
                RincianKomoditas(
                    komoditas=t.komoditas, volume_kg=0, nilai_rupiah=0, jumlah_transaksi=0
                ),
            )
            baris.volume_kg += t.volume
            baris.nilai_rupiah += t.nilai_total
            baris.jumlah_transaksi += 1

        dibuat = 0
        tersalurkan = 0
        if peran is Peran.petani:
            penawaran = await self._listing.daftar_penawaran_petani(id_pengguna)
            dibuat = len(penawaran)
            tersalurkan = sum(
                1 for p in penawaran if p.status is StatusPenawaran.tersalurkan
            )

        return DampakResponse(
            id_pengguna=id_pengguna,
            nilai_terpulihkan=round(nilai, 2),
            volume_dialihkan_kg=round(volume, 2),
            jumlah_koneksi_berhasil=len(selesai),
            jumlah_penawaran_dibuat=dibuat,
            jumlah_penawaran_tersalurkan=tersalurkan,
            tingkat_penyaluran=round(tersalurkan / dibuat, 3) if dibuat else None,
            transaksi_dibatalkan=len(dibatalkan),
            rincian_komoditas=sorted(
                per_komoditas.values(), key=lambda r: -r.nilai_rupiah
            ),
            catatan=self._catatan(len(selesai), len(dibatalkan)),
        )

    def _catatan(self, jumlah_selesai: int, jumlah_batal: int) -> str:
        if jumlah_selesai == 0 and jumlah_batal == 0:
            return (
                "Belum ada transaksi tercatat. Angka akan terisi setelah "
                "penawaran pertama tersalurkan."
            )
        bagian = [
            f"Dihitung dari {jumlah_selesai} transaksi selesai milik Anda sendiri."
        ]
        if jumlah_batal:
            bagian.append(
                f"{jumlah_batal} transaksi dibatalkan tidak dihitung sebagai nilai terpulihkan."
            )
        return " ".join(bagian)
