"""What trust needs from elsewhere.

Very little: reputation is computed from trust's own tables. The one external
fact is a user's role, and even that can be inferred from which side of a
transaction they sit on when onboarding is unavailable.
"""

from __future__ import annotations

from typing import Protocol

from terra.core.domain import RingkasanPengguna, RingkasanPenawaran


class PortPengguna(Protocol):
    async def ambil(self, id_pengguna: str) -> RingkasanPengguna | None:
        ...

    async def ambil_banyak(self, ids: list[str]) -> dict[str, RingkasanPengguna]:
        """Roles for many users in one query.

        `ringkasan_banyak` needs each user's role before it can aggregate their
        counts. Fetching them one at a time made a read-only endpoint cost a
        round trip per matched buyer.
        """
        ...


class PenggunaKosong:
    async def ambil(self, id_pengguna: str) -> RingkasanPengguna | None:
        return None

    async def ambil_banyak(self, ids: list[str]) -> dict[str, RingkasanPengguna]:
        return {}


class PortPenawaran(Protocol):
    """A mismatch report records the condition that WAS claimed (PRD F-04).

    Copying it onto the report at filing time means the comparison survives
    even if the offer is later edited or deleted.
    """

    async def ambil_penawaran(self, id_penawaran: str) -> RingkasanPenawaran | None:
        ...


class PenawaranKosong:
    """Fallback: reports still file, with an empty `kondisi_diklaim`."""

    async def ambil_penawaran(self, id_penawaran: str) -> RingkasanPenawaran | None:
        return None
