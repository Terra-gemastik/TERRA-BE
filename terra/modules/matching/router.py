"""HTTP layer for Epics D and E."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from terra.core.deps import ServisPencocokan
from terra.core.domain import Peran
from terra.core.security import PenggunaAuth, pengguna_saat_ini, wajib_peran

from .schemas import HasilPencocokanResponse, KecocokanTercatat

router = APIRouter(tags=["D/E · Pencocokan Dua Sisi"])


@router.get(
    "/penawaran/{id_penawaran}/pembeli",
    response_model=HasilPencocokanResponse,
    summary="Pembeli terdekat yang cocok, terurut (D-01 … D-06)",
)
async def cari_pembeli(
    id_penawaran: str,
    servis: ServisPencocokan,
    _: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
) -> HasilPencocokanResponse:
    """Forward flow: the farmer sees who can take this harvest.

    Ranked by condition relevance, then proximity (PRD D-03). Every row
    carries `alasan` -- the component scores and weights behind its position
    (NF-06). An empty result explains which filter removed each candidate
    rather than returning a bare empty list.

    Distance filters and ranks. It is never converted into a cost -- transport
    economics are out of scope (PRD §3.2).
    """
    return await servis.cari_pembeli(id_penawaran)


@router.get(
    "/penawaran/{id_penawaran}/kecocokan",
    response_model=list[KecocokanTercatat],
    summary="Kecocokan yang sudah tercatat untuk penawaran ini",
)
async def kecocokan_penawaran(
    id_penawaran: str,
    servis: ServisPencocokan,
    _: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
) -> list[KecocokanTercatat]:
    return await servis.kecocokan_penawaran(id_penawaran)


@router.get(
    "/kecocokan/saya",
    response_model=list[KecocokanTercatat],
    summary="Pasokan cocok yang masuk ke permintaan saya (E-02, E-03)",
)
async def kecocokan_saya(
    servis: ServisPencocokan,
    pengguna: Annotated[PenggunaAuth, Depends(wajib_peran(Peran.pembeli))],
) -> list[KecocokanTercatat]:
    """Reverse flow: what has matched the demands this buyer posted.

    These rows are created automatically when a farmer publishes matching
    supply -- the buyer does not search for them.
    """
    return await servis.kecocokan_pembeli(pengguna.id_pengguna)
