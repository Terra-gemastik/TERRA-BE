"""HTTP layer for Epic F."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status

from terra.core.deps import ServisTrust
from terra.core.domain import Peran, RingkasanReputasi, RingkasanTransaksi
from terra.core.errors import TidakDitemukan
from terra.core.security import PenggunaAuth, pengguna_saat_ini, wajib_peran

from .schemas import (
    BatalkanTransaksiRequest,
    BuatLaporanRequest,
    BuatTransaksiRequest,
    LaporanResponse,
    SelesaikanTransaksiRequest,
    TinjauLaporanRequest,
)

router = APIRouter(tags=["F · Kepercayaan & Verifikasi"])


# ---------------------------------------------------------- transactions ---
@router.post(
    "/transaksi",
    response_model=RingkasanTransaksi,
    status_code=status.HTTP_201_CREATED,
    summary="Catat kesepakatan transaksi",
)
async def buat_transaksi(
    payload: BuatTransaksiRequest,
    servis: ServisTrust,
    pengguna: Annotated[PenggunaAuth, Depends(wajib_peran(Peran.petani))],
) -> RingkasanTransaksi:
    """Record an agreed deal.

    Terra records that an agreement happened; it does not process payment or
    hold funds (out of scope, PRD §3.2). This record is what both reputation
    directions and the impact dashboard are computed from.
    """
    return await servis.buat_transaksi(
        id_petani=pengguna.id_pengguna,
        id_pembeli=payload.id_pembeli,
        id_penawaran=payload.id_penawaran,
        volume=payload.volume,
        nilai_total=payload.nilai_total,
    )


@router.post(
    "/transaksi/{id_transaksi}/selesai",
    response_model=RingkasanTransaksi,
    summary="Selesaikan transaksi dan beri penilaian (§10.1 langkah 8)",
)
async def selesaikan_transaksi(
    id_transaksi: str,
    payload: SelesaikanTransaksiRequest,
    servis: ServisTrust,
    pengguna: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
) -> RingkasanTransaksi:
    return await servis.selesaikan(
        id_transaksi=id_transaksi,
        id_pengguna=pengguna.id_pengguna,
        rating_untuk_petani=payload.rating_untuk_petani,
        rating_untuk_pembeli=payload.rating_untuk_pembeli,
        nilai_total=payload.nilai_total,
    )


@router.post(
    "/transaksi/{id_transaksi}/batal",
    response_model=RingkasanTransaksi,
    summary="Batalkan transaksi yang sudah disepakati (F-06)",
)
async def batalkan_transaksi(
    id_transaksi: str,
    payload: BatalkanTransaksiRequest,
    servis: ServisTrust,
    pengguna: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
) -> RingkasanTransaksi:
    """Cancel after agreement -- recorded against whoever cancelled.

    This is the buyer-side accountability half of PRD F-06: the interview
    finding was that farmers absorb 100% of the loss when a verbally-agreed
    order is pulled, with no reputational consequence for the buyer.
    """
    return await servis.batalkan(
        id_transaksi=id_transaksi, id_pengguna=pengguna.id_pengguna
    )


@router.get(
    "/transaksi/saya",
    response_model=list[RingkasanTransaksi],
    summary="Riwayat transaksi saya",
)
async def transaksi_saya(
    servis: ServisTrust,
    pengguna: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
) -> list[RingkasanTransaksi]:
    return await servis.riwayat_transaksi(pengguna.id_pengguna)


# --------------------------------------------------------------- reports ---
@router.post(
    "/laporan",
    response_model=LaporanResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Laporkan ketidaksesuaian kondisi (F-04)",
)
async def buat_laporan(
    payload: BuatLaporanRequest,
    servis: ServisTrust,
    pengguna: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
) -> LaporanResponse:
    """File a post-transaction mismatch report with comparison photos."""
    return await servis.laporkan_ketidaksesuaian(
        id_transaksi=payload.id_transaksi,
        id_pelapor=pengguna.id_pengguna,
        kondisi_ditemukan=payload.kondisi_ditemukan,
        catatan=payload.catatan,
        foto_pembanding=payload.foto_pembanding,
    )


@router.post(
    "/laporan/{id_laporan}/tinjau",
    response_model=LaporanResponse,
    summary="Tinjau laporan: konfirmasi atau tolak (F-05)",
)
async def tinjau_laporan(
    id_laporan: str,
    payload: TinjauLaporanRequest,
    servis: ServisTrust,
    _: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
) -> LaporanResponse:
    """Confirm or reject a report; only confirmed ones move a score.

    ⚠️ **Belum ada peran moderator.** Endpoint ini terbuka untuk semua
    pengguna terautentikasi, yang jelas tidak memadai di luar MVP. Autentikasi
    tingkat produksi berada di luar lingkup saat ini (context.md) -- siapa pun
    yang menambahkan peran pengguna sebaiknya menutup endpoint ini lebih dulu.
    """
    return await servis.tinjau_laporan(id_laporan=id_laporan, status=payload.status)


@router.get(
    "/laporan/terhadap/{id_pengguna}",
    response_model=list[LaporanResponse],
    summary="Laporan terhadap seorang pengguna",
)
async def laporan_terhadap(
    id_pengguna: str,
    servis: ServisTrust,
    _: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
) -> list[LaporanResponse]:
    return await servis.daftar_laporan(id_pengguna)


# ------------------------------------------------------------ reputation ---
@router.get(
    "/reputasi/{id_pengguna}",
    response_model=RingkasanReputasi,
    summary="Reputasi dua arah seorang pengguna (F-05, F-06, F-07)",
)
async def reputasi(
    id_pengguna: str,
    servis: ServisTrust,
    _: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
) -> RingkasanReputasi:
    """Reputation derived from logged events, not from free-text reviews.

    `ringkasan_teks` states what the numbers are made of, so the counterparty
    sees the basis and not just a figure (PRD F-06 acceptance).
    """
    ringkasan = await servis.ringkasan(id_pengguna)
    if ringkasan is None:
        raise TidakDitemukan(f"Pengguna {id_pengguna} tidak ditemukan.")
    return ringkasan
