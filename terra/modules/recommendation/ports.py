"""What recommendation needs from elsewhere."""

from __future__ import annotations

from typing import Protocol

from terra.core.domain import (
    JenisUsaha,
    KetersediaanPembeli,
    RingkasanPenawaran,
)


class PortPenawaran(Protocol):
    async def ambil_penawaran(self, id_penawaran: str) -> RingkasanPenawaran | None:
        ...


class PenawaranKosong:
    async def ambil_penawaran(self, id_penawaran: str) -> RingkasanPenawaran | None:
        return None


class PortPencocokan(Protocol):
    """PRD C-03: mark each option with whether a buyer exists nearby."""

    async def ketersediaan_pembeli(
        self,
        penawaran: RingkasanPenawaran,
        jenis_usaha: list[JenisUsaha],
    ) -> KetersediaanPembeli:
        ...


class PencocokanKosong:
    """Fallback when matching is absent.

    Returns "no buyer found", which the response renders as *informational
    only* -- exactly the wording PRD C-03 specifies for that case. The
    recommendations themselves still work, because they come from the rule
    base, not from matching.
    """

    async def ketersediaan_pembeli(
        self,
        penawaran: RingkasanPenawaran,
        jenis_usaha: list[JenisUsaha],
    ) -> KetersediaanPembeli:
        return KetersediaanPembeli()
