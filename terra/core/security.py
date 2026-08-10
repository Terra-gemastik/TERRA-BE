"""Minimal identity for the MVP.

context.md, "Explicit Non-Goals": production-grade authentication is out of
scope -- "basic auth or session tokens are sufficient for MVP; this is not a
security-hardening exercise right now."

So: the client sends an opaque token in the `X-Terra-Token` header, and it is
looked up against `pengguna.token_akses`. No passwords, no hashing, no
expiry, no refresh. Seed users have readable tokens (`demo-petani-1`) so the
whole API can be driven from Swagger UI by pasting one string into Authorize.

WHEN THIS NEEDS REPLACING
    Before any real user data exists. Swap the body of `pengguna_saat_ini`
    for real credential verification; the dependency signature stays the same
    so no router changes.

`pengguna` is the only table `core` touches directly. Identity is genuinely
cross-cutting -- every module foreign-keys to it -- and routing auth through
the onboarding module would make auth break the moment someone deletes that
folder.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from fastapi.security import APIKeyHeader
from psycopg import AsyncConnection
from pydantic import BaseModel

from terra.core.db import get_conn
from terra.core.domain import Peran
from terra.core.errors import DilarangAkses, TidakBerwenang

# Declared as a security scheme rather than a plain header so Swagger UI grows
# an **Authorize** button: paste a seed token once and every endpoint on the
# page is usable. That is the whole manual test surface for this build, so it
# is worth the one extra import.
skema_token = APIKeyHeader(
    name="X-Terra-Token",
    auto_error=False,
    description=(
        "Token pengguna. Data demo: `demo-petani-1`, `demo-petani-2`, "
        "`demo-pembeli-1` … `demo-pembeli-6`."
    ),
)


class PenggunaAuth(BaseModel):
    """Just enough identity to authorise a request."""

    id_pengguna: str
    nama: str
    peran: Peran


async def pengguna_saat_ini(
    conn: Annotated[AsyncConnection, Depends(get_conn)],
    token: Annotated[str | None, Depends(skema_token)] = None,
) -> PenggunaAuth:
    if not token:
        raise TidakBerwenang(
            "Header X-Terra-Token wajib diisi. Di /docs, tekan tombol Authorize "
            "lalu isi salah satu token demo (mis. demo-petani-1)."
        )

    async with conn.cursor() as cur:
        await cur.execute(
            "SELECT id_pengguna, nama, peran FROM pengguna WHERE token_akses = %s",
            (token,),
        )
        baris = await cur.fetchone()

    if baris is None:
        raise TidakBerwenang("Token tidak dikenali.")

    return PenggunaAuth(**baris)


def wajib_peran(peran: Peran):
    """Dependency factory restricting an endpoint to one role."""

    async def _pemeriksa(
        pengguna: Annotated[PenggunaAuth, Depends(pengguna_saat_ini)],
    ) -> PenggunaAuth:
        if pengguna.peran is not peran:
            raise DilarangAkses(
                f"Endpoint ini hanya untuk {peran.value}, "
                f"akun Anda terdaftar sebagai {pengguna.peran.value}."
            )
        return pengguna

    return _pemeriksa
