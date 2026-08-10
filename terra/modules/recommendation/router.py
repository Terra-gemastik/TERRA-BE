"""HTTP layer for Epic C."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from terra.core.deps import ServisRekomendasi
from terra.core.security import PenggunaAuth, pengguna_saat_ini

from .rules import BasisPengetahuan, muat
from .schemas import RekomendasiResponse

router = APIRouter(tags=["C · Rekomendasi Penyaluran"])


@router.get(
    "/penawaran/{id_penawaran}/rekomendasi",
    response_model=RekomendasiResponse,
    summary="2-3 opsi penyaluran untuk sebuah penawaran (C-01 … C-05)",
)
async def rekomendasi(
    id_penawaran: str,
    servis: ServisRekomendasi,
    _: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
) -> RekomendasiResponse:
    """Disposal/sale options for a published offer.

    Every option carries `id_aturan` -- the row in `config/rule_base.yaml`
    that produced it (PRD C-01 acceptance, NF-06). Options are also marked
    with whether a matching buyer actually exists nearby (C-03).
    """
    return await servis.untuk_penawaran(id_penawaran)


@router.get(
    "/basis-aturan",
    response_model=BasisPengetahuan,
    summary="Isi basis pengetahuan saat ini (C-04)",
)
async def basis_aturan() -> BasisPengetahuan:
    """The whole rule table as currently loaded.

    Exposed so the team can confirm an edit to `config/rule_base.yaml`
    actually took effect, without database access or a redeploy.

    ⚠️ Isi tabel ini masih berasal dari studi literatur dan belum divalidasi
    lewat wawancara pembeli (PRD §15).
    """
    return muat()
