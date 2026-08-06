"""What onboarding needs from elsewhere.

Declared here as a Protocol rather than imported from the trust module, so
onboarding compiles and runs whether or not `terra/modules/trust/` exists.
`core/deps.py` supplies either the real trust service or a null object.
"""

from __future__ import annotations

from typing import Protocol

from terra.core.domain import RingkasanReputasi


class PortReputasi(Protocol):
    """PRD A-04: profile shows a reputation summary once history exists."""

    async def ringkasan(self, id_pengguna: str) -> RingkasanReputasi | None:
        ...


class ReputasiKosong:
    """Fallback used when the trust module is absent.

    A-04 is explicitly conditional ("once transaction history exists"), so
    returning nothing here degrades the profile response by one optional
    field instead of failing the request.
    """

    async def ringkasan(self, id_pengguna: str) -> RingkasanReputasi | None:
        return None
