"""What community needs from elsewhere."""

from __future__ import annotations

from typing import Protocol

from terra.core.domain import RingkasanPengguna, RingkasanPenawaran


class PortListing(Protocol):
    async def ambil_penawaran(self, id_penawaran: str) -> RingkasanPenawaran | None:
        ...

    async def daftar_penawaran_aktif(self) -> list[RingkasanPenawaran]:
        ...


class ListingKosong:
    async def ambil_penawaran(self, id_penawaran: str) -> RingkasanPenawaran | None:
        return None

    async def daftar_penawaran_aktif(self) -> list[RingkasanPenawaran]:
        return []


class PortPengguna(Protocol):
    """Cards show a general location, which comes from the user profile."""

    async def ambil(self, id_pengguna: str) -> RingkasanPengguna | None:
        ...

    async def ambil_banyak(self, ids: list[str]) -> dict[str, RingkasanPengguna]:
        ...


class PenggunaKosong:
    async def ambil(self, id_pengguna: str) -> RingkasanPengguna | None:
        return None

    async def ambil_banyak(self, ids: list[str]) -> dict[str, RingkasanPengguna]:
        return {}
