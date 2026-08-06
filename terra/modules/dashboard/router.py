"""HTTP layer for Epic I."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from terra.core.deps import ServisDashboard
from terra.core.security import PenggunaAuth, pengguna_saat_ini

from .schemas import DampakResponse

router = APIRouter(prefix="/dampak", tags=["I · Dasbor Dampak"])


@router.get(
    "/saya",
    response_model=DampakResponse,
    summary="Dampak kumulatif saya (I-01, I-02)",
)
async def dampak_saya(
    servis: ServisDashboard,
    pengguna: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
) -> DampakResponse:
    """Cumulative value recovered, volume diverted, successful connections.

    Aggregated from the signed-in user's own transaction history (I-02) --
    no platform-wide figures, and nothing extrapolated.
    """
    return await servis.dampak(pengguna.id_pengguna, pengguna.peran)
