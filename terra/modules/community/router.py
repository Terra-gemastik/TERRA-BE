"""HTTP layer for Epic G."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from terra.core.deps import ServisKomunitas
from terra.core.security import PenggunaAuth, pengguna_saat_ini

from .schemas import (
    BuatPosRequest,
    KartuBerbagi,
    PapanKomunitasResponse,
    PosKomunitas,
)

router = APIRouter(tags=["G · Komunitas & Berbagi"])


@router.get(
    "/penawaran/{id_penawaran}/kartu",
    response_model=KartuBerbagi,
    summary="Kartu penawaran siap dibagikan (G-01)",
)
async def kartu_penawaran(
    id_penawaran: str,
    servis: ServisKomunitas,
    _: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
) -> KartuBerbagi:
    """Card content for the native share sheet.

    Returns data, not a rendered page: the React Native app draws the card and
    hands it to the OS share sheet (G-02). There is no web surface in this
    product, so the §6.7 acceptance criterion about a WhatsApp *link preview*
    is not met -- that would require a public HTML page with OG tags.

    `lokasi_umum` is deliberately coarse. Cards land in open groups, and the
    farmer's exact pin should not travel with them.
    """
    return await servis.kartu(id_penawaran)


@router.post(
    "/penawaran/{id_penawaran}/kartu/dibagikan",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Catat bahwa kartu benar-benar dibagikan (analitik §12)",
)
async def catat_berbagi(
    id_penawaran: str,
    servis: ServisKomunitas,
    pengguna: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
    kanal: Annotated[str, Query(examples=["whatsapp", "facebook"])] = "lainnya",
) -> None:
    """Called by the app after the share sheet closes.

    Feeds the `card_shared` metric -- how much the external-channel path is
    actually used, which is one of the proposal's core behavioural claims.
    """
    await servis.catat_berbagi(id_penawaran, pengguna.id_pengguna, kanal)


@router.get(
    "/komunitas/papan",
    response_model=PapanKomunitasResponse,
    summary="Papan komunitas regional (G-03)",
)
async def papan(
    servis: ServisKomunitas,
    _: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
    wilayah: Annotated[str | None, Query(examples=["Lembang"])] = None,
) -> PapanKomunitasResponse:
    """Active listings and discussion for an area.

    A passive information surface. No shipment pooling is built on top of it,
    by design (PRD G-04, §3.2).
    """
    return await servis.papan(wilayah)


@router.post(
    "/komunitas/pos",
    response_model=PosKomunitas,
    status_code=status.HTTP_201_CREATED,
    summary="Tulis pos di papan komunitas (G-03)",
)
async def buat_pos(
    payload: BuatPosRequest,
    servis: ServisKomunitas,
    pengguna: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
) -> PosKomunitas:
    return await servis.buat_pos(
        id_penulis=pengguna.id_pengguna, wilayah=payload.wilayah, isi=payload.isi
    )
