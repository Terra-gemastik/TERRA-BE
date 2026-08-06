"""HTTP layer for Epic H."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from terra.core.deps import ServisNotifikasi
from terra.core.security import PenggunaAuth, pengguna_saat_ini

from .schemas import NotifikasiResponse

router = APIRouter(prefix="/notifikasi", tags=["H · Notifikasi"])


@router.get(
    "/saya",
    response_model=list[NotifikasiResponse],
    summary="Notifikasi saya, yang mendesak lebih dulu (H-01, H-02)",
)
async def notifikasi_saya(
    servis: ServisNotifikasi,
    pengguna: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
) -> list[NotifikasiResponse]:
    """Notifications for the signed-in user.

    ⚠️ **Pengiriman push masih placeholder.** Notifikasi disusun, diberi
    prioritas dan disimpan sungguhan, tapi tidak dikirim ke perangkat -- lihat
    `status_kirim` dan `modules/notifications/pengirim.py`. Endpoint ini
    adalah cara memverifikasi bahwa pencocokan balik (E-03) benar-benar
    memicu notifikasi ke pembeli yang tepat.
    """
    return await servis.daftar(pengguna.id_pengguna)


@router.post(
    "/{id_notifikasi}/dibaca",
    response_model=NotifikasiResponse,
    summary="Tandai notifikasi sudah dibaca",
)
async def tandai_dibaca(
    id_notifikasi: str,
    servis: ServisNotifikasi,
    pengguna: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
) -> NotifikasiResponse:
    return await servis.tandai_dibaca(id_notifikasi, pengguna.id_pengguna)
