"""What listings needs from elsewhere."""

from __future__ import annotations

from typing import Protocol

from terra.core.domain import (
    RingkasanKlasifikasi,
    RingkasanPengguna,
    RingkasanPenawaran,
)


class PortKlasifikasi(Protocol):
    """Turning a classification run into a published offer (PRD §10.1 step 5)."""

    async def ambil(self, id_klasifikasi: str) -> RingkasanKlasifikasi | None:
        ...

    async def pemilik(self, id_klasifikasi: str) -> str | None:
        ...


class KlasifikasiKosong:
    """Fallback: offers can still be created via the manual condition path."""

    async def ambil(self, id_klasifikasi: str) -> RingkasanKlasifikasi | None:
        return None

    async def pemilik(self, id_klasifikasi: str) -> str | None:
        return None


class PortPengguna(Protocol):
    """An offer defaults to the farmer's registered location (PRD A-02)."""

    async def ambil(self, id_pengguna: str) -> RingkasanPengguna | None:
        ...


class PenggunaKosong:
    async def ambil(self, id_pengguna: str) -> RingkasanPengguna | None:
        return None


class PortPencocokan(Protocol):
    """PRD E-02: every new offer is checked against all active demand.

    Listings triggers the scan but knows nothing about how matching works or
    that notifications exist -- matching notifies its own downstream.
    """

    async def pindai_permintaan_aktif(self, penawaran: RingkasanPenawaran) -> int:
        """Returns how many standing demands matched."""
        ...


class PencocokanKosong:
    """Fallback: offers are still created, they just are not auto-matched."""

    async def pindai_permintaan_aktif(self, penawaran: RingkasanPenawaran) -> int:
        return 0
