"""What dashboard needs from elsewhere."""

from __future__ import annotations

from typing import Protocol

from terra.core.domain import RingkasanPenawaran, RingkasanTransaksi


class PortTransaksi(Protocol):
    async def riwayat_transaksi(self, id_pengguna: str) -> list[RingkasanTransaksi]:
        ...


class TransaksiKosong:
    """Fallback: the dashboard renders zeroes with an explanatory note."""

    async def riwayat_transaksi(self, id_pengguna: str) -> list[RingkasanTransaksi]:
        return []


class PortListing(Protocol):
    async def daftar_penawaran_petani(
        self, id_petani: str
    ) -> list[RingkasanPenawaran]:
        ...


class ListingKosong:
    async def daftar_penawaran_petani(
        self, id_petani: str
    ) -> list[RingkasanPenawaran]:
        return []
