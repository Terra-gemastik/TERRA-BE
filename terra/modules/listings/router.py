"""HTTP layer for offers and demands."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from terra.core.deps import ServisListings
from terra.core.domain import Komoditas, Peran, StatusPenawaran
from terra.core.security import PenggunaAuth, pengguna_saat_ini, wajib_peran

from .schemas import (
    BuatPenawaranRequest,
    BuatPermintaanRequest,
    PenawaranResponse,
    PermintaanResponse,
)

router = APIRouter(tags=["D/E · Penawaran & Permintaan"])


# --------------------------------------------------------------- offers ---
@router.post(
    "/penawaran",
    response_model=PenawaranResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Publikasikan penawaran panen (§10.1 langkah 5)",
)
async def buat_penawaran(
    payload: BuatPenawaranRequest,
    servis: ServisListings,
    pengguna: Annotated[PenggunaAuth, Depends(wajib_peran(Peran.petani))],
) -> PenawaranResponse:
    """Publish harvest so buyers can find it.

    Creating an offer immediately runs it against every active buyer demand
    (PRD E-02) and notifies whoever matches (E-03). `jumlah_permintaan_cocok`
    in the response tells you how many buyers were alerted.
    """
    return await servis.buat_penawaran(
        id_petani=pengguna.id_pengguna,
        id_klasifikasi=payload.id_klasifikasi,
        komoditas=payload.komoditas,
        pemicu=payload.pemicu,
        jenis_kondisi=payload.jenis_kondisi,
        tingkat_keparahan=payload.tingkat_keparahan,
        citra=payload.citra,
        volume=payload.volume,
        lama_sejak_panen=payload.lama_sejak_panen,
        kondisi_penyimpanan=payload.kondisi_penyimpanan,
        koordinat=payload.koordinat,
    )


@router.get(
    "/penawaran",
    response_model=list[PenawaranResponse],
    summary="Daftar penawaran",
)
async def daftar_penawaran(
    servis: ServisListings,
    _: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
    komoditas: Annotated[Komoditas | None, Query()] = None,
    status_penawaran: Annotated[StatusPenawaran | None, Query()] = None,
) -> list[PenawaranResponse]:
    return await servis.daftar_penawaran(
        status=status_penawaran, komoditas=komoditas
    )


@router.get(
    "/penawaran/saya",
    response_model=list[PenawaranResponse],
    summary="Penawaran milik saya",
)
async def penawaran_saya(
    servis: ServisListings,
    pengguna: Annotated[PenggunaAuth, Depends(wajib_peran(Peran.petani))],
) -> list[PenawaranResponse]:
    return await servis.daftar_penawaran(id_petani=pengguna.id_pengguna)


@router.get(
    "/penawaran/{id_penawaran}",
    response_model=PenawaranResponse,
    summary="Detail penawaran",
)
async def detail_penawaran(
    id_penawaran: str,
    servis: ServisListings,
    _: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
) -> PenawaranResponse:
    return await servis.penawaran(id_penawaran)


@router.post(
    "/penawaran/{id_penawaran}/tersalurkan",
    response_model=PenawaranResponse,
    summary="Tandai penawaran sudah tersalurkan",
)
async def tandai_tersalurkan(
    id_penawaran: str,
    servis: ServisListings,
    pengguna: Annotated[PenggunaAuth, Depends(wajib_peran(Peran.petani))],
) -> PenawaranResponse:
    return await servis.tandai_tersalurkan(id_penawaran, pengguna.id_pengguna)


# -------------------------------------------------------------- demands ---
@router.post(
    "/permintaan",
    response_model=PermintaanResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Pasang permintaan pembeli (E-01)",
)
async def buat_permintaan(
    payload: BuatPermintaanRequest,
    servis: ServisListings,
    pengguna: Annotated[PenggunaAuth, Depends(wajib_peran(Peran.pembeli))],
) -> PermintaanResponse:
    """Post standing demand -- the reverse flow (PRD §10.2).

    Farmers publishing matching supply after this will trigger a notification
    to you, without you searching.
    """
    return await servis.buat_permintaan(
        id_pembeli=pengguna.id_pengguna,
        jenis_usaha=None,  # taken from the buyer profile (A-03)
        komoditas_dicari=payload.komoditas_dicari,
        kondisi_diterima=payload.kondisi_diterima,
        keparahan_maksimal=payload.keparahan_maksimal,
        volume_minimum=payload.volume_minimum,
        volume_dibutuhkan=payload.volume_dibutuhkan,
        radius_maksimal=payload.radius_maksimal,
        rentang_harga=payload.rentang_harga,
        koordinat=payload.koordinat,
        berlaku_hingga=payload.berlaku_hingga,
    )


@router.get(
    "/permintaan/saya",
    response_model=list[PermintaanResponse],
    summary="Permintaan milik saya",
)
async def permintaan_saya(
    servis: ServisListings,
    pengguna: Annotated[PenggunaAuth, Depends(wajib_peran(Peran.pembeli))],
) -> list[PermintaanResponse]:
    return await servis.daftar_permintaan_pembeli(pengguna.id_pengguna)


@router.post(
    "/permintaan/{id_permintaan}/tutup",
    response_model=PermintaanResponse,
    summary="Tutup permintaan lebih awal (E-04)",
)
async def tutup_permintaan(
    id_permintaan: str,
    servis: ServisListings,
    pengguna: Annotated[PenggunaAuth, Depends(wajib_peran(Peran.pembeli))],
) -> PermintaanResponse:
    return await servis.tutup_permintaan(id_permintaan, pengguna.id_pengguna)
