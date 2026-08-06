"""What classification needs from elsewhere."""

from __future__ import annotations

from typing import Protocol

from terra.core.domain import RingkasanPengguna


class PortPengguna(Protocol):
    """PRD F-02 needs the farmer's registered location to compare against.

    Only the registered coordinates are used; nothing else about the profile
    matters here.
    """

    async def ambil(self, id_pengguna: str) -> RingkasanPengguna | None:
        ...


class PenggunaKosong:
    """Fallback when onboarding is absent: the geotag check is skipped.

    F-02 is P1 and explicitly a review flag rather than a gate, so skipping it
    degrades verification without blocking classification.
    """

    async def ambil(self, id_pengguna: str) -> RingkasanPengguna | None:
        return None
