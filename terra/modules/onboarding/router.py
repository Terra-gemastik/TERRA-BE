"""HTTP layer for Epic A. No logic here -- translate, delegate, return."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status

from terra.core.deps import ServisOnboarding
from terra.core.domain import Peran, RingkasanPengguna
from terra.core.security import PenggunaAuth, pengguna_saat_ini

from .schemas import (
    DaftarPembeliRequest,
    DaftarPetaniRequest,
    PendaftaranResponse,
    PerbaruiLokasiRequest,
    ProfilResponse,
)

router = APIRouter(prefix="/onboarding", tags=["A · Onboarding & Profil"])


@router.post(
    "/petani",
    response_model=PendaftaranResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Daftar sebagai petani (A-01, A-02)",
)
async def daftar_petani(
    payload: DaftarPetaniRequest,
    servis: ServisOnboarding,
) -> PendaftaranResponse:
    """Sign up on the supply side.

    Returns an access token -- copy it into the **Authorize** button at the
    top of this page to use it for the rest of the flow.
    """
    return await servis.daftar_petani(
        nama=payload.nama,
        koordinat=payload.koordinat,
        komoditas_utama=payload.komoditas_utama,
        alamat_umum=payload.alamat_umum,
        nomor_whatsapp=payload.nomor_whatsapp,
    )


@router.post(
    "/pembeli",
    response_model=PendaftaranResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Daftar sebagai pembeli (A-01, A-03)",
)
async def daftar_pembeli(
    payload: DaftarPembeliRequest,
    servis: ServisOnboarding,
) -> PendaftaranResponse:
    return await servis.daftar_pembeli(
        nama=payload.nama,
        jenis_usaha=payload.jenis_usaha,
        nama_usaha=payload.nama_usaha,
        koordinat=payload.koordinat,
        alamat_umum=payload.alamat_umum,
        nomor_whatsapp=payload.nomor_whatsapp,
    )


@router.get(
    "/saya",
    response_model=ProfilResponse,
    summary="Profil saya, termasuk ringkasan reputasi (A-04)",
)
async def profil_saya(
    servis: ServisOnboarding,
    pengguna: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
) -> ProfilResponse:
    return await servis.profil(pengguna.id_pengguna)


@router.patch(
    "/saya/lokasi",
    response_model=ProfilResponse,
    summary="Perbarui lokasi utama (A-02)",
)
async def perbarui_lokasi(
    payload: PerbaruiLokasiRequest,
    servis: ServisOnboarding,
    pengguna: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
) -> ProfilResponse:
    return await servis.perbarui_lokasi(
        pengguna.id_pengguna, payload.koordinat, payload.alamat_umum
    )


@router.get(
    "/pengguna/{id_pengguna}",
    response_model=ProfilResponse,
    summary="Lihat profil pihak lain (F-07: reputasi terlihat sebelum kontak)",
)
async def profil_pengguna(
    id_pengguna: str,
    servis: ServisOnboarding,
    _: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
) -> ProfilResponse:
    return await servis.profil(id_pengguna)


@router.get(
    "/pembeli",
    response_model=list[RingkasanPengguna],
    summary="Daftar seluruh pembeli terdaftar (bantuan demo)",
)
async def daftar_pembeli_terdaftar(servis: ServisOnboarding) -> list[RingkasanPengguna]:
    """Convenience listing so a demo can see who exists without a DB client.

    Not part of any PRD requirement.
    """
    return await servis.daftar(Peran.pembeli)
