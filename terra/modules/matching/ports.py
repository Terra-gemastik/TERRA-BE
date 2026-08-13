"""What matching needs from elsewhere."""

from __future__ import annotations

from typing import Protocol

from terra.core.domain import (
    Komoditas,
    RingkasanPengguna,
    RingkasanPenawaran,
    RingkasanPermintaan,
    RingkasanReputasi,
)


class PortListing(Protocol):
    async def ambil_penawaran(self, id_penawaran: str) -> RingkasanPenawaran | None:
        ...

    async def daftar_permintaan_aktif(
        self, komoditas: Komoditas | None = None
    ) -> list[RingkasanPermintaan]:
        ...


class ListingKosong:
    """Fallback: without listings there is nothing to match, so match nothing."""

    async def ambil_penawaran(self, id_penawaran: str) -> RingkasanPenawaran | None:
        return None

    async def daftar_permintaan_aktif(
        self, komoditas: Komoditas | None = None
    ) -> list[RingkasanPermintaan]:
        return []


class PortPengguna(Protocol):
    async def ambil_banyak(self, ids: list[str]) -> dict[str, RingkasanPengguna]:
        ...


class PenggunaKosong:
    async def ambil_banyak(self, ids: list[str]) -> dict[str, RingkasanPengguna]:
        return {}


class PortReputasi(Protocol):
    """PRD D-05: the farmer sees each buyer's reputation next to the listing."""

    async def ringkasan_banyak(self, ids: list[str]) -> dict[str, RingkasanReputasi]:
        ...


class ReputasiKosong:
    """Fallback: matches still rank and display, just without trust scores.

    D-05 is P1, so this degrades one column rather than the feature.
    """

    async def ringkasan_banyak(self, ids: list[str]) -> dict[str, RingkasanReputasi]:
        return {}


class PortNotifikasi(Protocol):
    """PRD E-03: notify a buyer when matching supply appears."""

    async def kirim_kecocokan(
        self,
        *,
        id_penerima: str,
        penawaran: RingkasanPenawaran,
        permintaan: RingkasanPermintaan,
        jarak_km: float,
    ) -> None:
        ...

    async def kirim_kecocokan_banyak(self, kiriman: list[dict]) -> int:
        """Notify several buyers about the same offer in one write.

        Used by the reverse scan, which runs inside `POST /penawaran`. Sending
        one at a time cost a round trip per buyer and pushed that request past
        the platform's function timeout.
        """
        ...


class NotifikasiKosong:
    """Fallback: matches are still recorded in `kecocokan`, nothing is sent."""

    async def kirim_kecocokan(
        self,
        *,
        id_penerima: str,
        penawaran: RingkasanPenawaran,
        permintaan: RingkasanPermintaan,
        jarak_km: float,
    ) -> None:
        return None

    async def kirim_kecocokan_banyak(self, kiriman: list[dict]) -> int:
        return 0
