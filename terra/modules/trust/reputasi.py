"""Reputation arithmetic -- pure functions, PRD F-05, F-06.

Separated from storage so the scoring rules can be read in one screen and
argued about without a database in the way.

PRD F-06 acceptance criteria, restated as code contracts:

* A farmer with confirmed mismatch reports must score visibly lower than one
  with none -> `tingkat_akurasi_deskripsi` falls with each confirmed report.
* A buyer with a cancellation history must score visibly lower -> the
  reliability figure divides completed deals by deals entered into.
* Neither score may be a bare star rating disconnected from events -> every
  field here is a count or a ratio of counts, and `ringkasan_teks` spells out
  what produced it.
"""

from __future__ import annotations

from dataclasses import dataclass

from terra.core.domain import Peran, RingkasanReputasi


@dataclass
class HitunganMentah:
    """Raw event counts pulled from `transaksi` and `laporan_ketidaksesuaian`."""

    transaksi_selesai: int = 0
    transaksi_dibatalkan_sendiri: int = 0
    laporan_terkonfirmasi: int = 0
    laporan_menunggu: int = 0
    jumlah_rating: int = 0
    total_rating: float = 0.0


def hitung(
    id_pengguna: str, peran: Peran, mentah: HitunganMentah
) -> RingkasanReputasi:
    """Turn raw counts into the reputation shape other modules consume."""
    total_kesepakatan = mentah.transaksi_selesai + mentah.transaksi_dibatalkan_sendiri

    skor_rata_rata = (
        round(mentah.total_rating / mentah.jumlah_rating, 2)
        if mentah.jumlah_rating
        else None
    )

    akurasi: float | None = None
    if peran is Peran.petani and mentah.transaksi_selesai:
        # PRD §8: "proportion of transactions without mismatch report".
        bersih = max(0, mentah.transaksi_selesai - mentah.laporan_terkonfirmasi)
        akurasi = round(bersih / mentah.transaksi_selesai, 3)
    elif peran is Peran.pembeli and total_kesepakatan:
        # The buyer-side mirror: deals honoured out of deals entered into.
        akurasi = round(mentah.transaksi_selesai / total_kesepakatan, 3)

    return RingkasanReputasi(
        id_pengguna=id_pengguna,
        peran=peran,
        jumlah_transaksi=mentah.transaksi_selesai,
        skor_rata_rata=skor_rata_rata,
        jumlah_laporan_ketidaksesuaian=mentah.laporan_terkonfirmasi,
        jumlah_pembatalan_sepihak=mentah.transaksi_dibatalkan_sendiri,
        tingkat_akurasi_deskripsi=akurasi,
        ringkasan_teks=_ringkasan_teks(peran, mentah, skor_rata_rata, akurasi),
    )


def _ringkasan_teks(
    peran: Peran,
    mentah: HitunganMentah,
    skor_rata_rata: float | None,
    akurasi: float | None,
) -> str:
    """Plain-language basis for the numbers (PRD F-06, NF-06).

    The counterparty sees what the score is made of, not just a figure.
    """
    if mentah.transaksi_selesai == 0 and mentah.transaksi_dibatalkan_sendiri == 0:
        return "Belum ada riwayat transaksi -- skor belum dapat dihitung."

    bagian = [f"{mentah.transaksi_selesai} transaksi selesai"]

    if peran is Peran.petani:
        if mentah.laporan_terkonfirmasi:
            bagian.append(
                f"{mentah.laporan_terkonfirmasi} laporan ketidaksesuaian terkonfirmasi"
            )
        else:
            bagian.append("tanpa laporan ketidaksesuaian terkonfirmasi")
        if akurasi is not None:
            bagian.append(f"akurasi deskripsi {akurasi:.0%}")
    else:
        if mentah.transaksi_dibatalkan_sendiri:
            bagian.append(
                f"{mentah.transaksi_dibatalkan_sendiri} pembatalan sepihak setelah kesepakatan"
            )
        else:
            bagian.append("tanpa pembatalan sepihak")
        if akurasi is not None:
            bagian.append(f"keandalan {akurasi:.0%}")

    if skor_rata_rata is not None:
        bagian.append(f"rata-rata penilaian {skor_rata_rata}/5 dari {mentah.jumlah_rating} penilaian")

    if mentah.laporan_menunggu:
        bagian.append(f"{mentah.laporan_menunggu} laporan masih menunggu peninjauan")

    return ", ".join(bagian).capitalize() + "."
