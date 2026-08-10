"""HTTP request/response shapes for Epic A.

These are the contract the React Native app is built against, so they are
part of the public API surface and should change deliberately.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from terra.core.domain import (
    JenisUsaha,
    Komoditas,
    Koordinat,
    Peran,
    RingkasanReputasi,
)


class DaftarPetaniRequest(BaseModel):
    """PRD A-01 + A-02. Deliberately few fields (NF-02: max 3 steps)."""

    nama: str = Field(min_length=2, max_length=120, examples=["Pak Dedi"])
    koordinat: Koordinat
    komoditas_utama: list[Komoditas] = Field(
        default_factory=list, examples=[["tomat", "wortel"]]
    )
    alamat_umum: str | None = Field(
        default=None,
        description="Lokasi umum yang ditampilkan ke pihak lain, bukan titik persis.",
        examples=["Lembang, Bandung Barat"],
    )
    nomor_whatsapp: str | None = Field(default=None, examples=["6281234567890"])


class DaftarPembeliRequest(BaseModel):
    """PRD A-01 + A-03."""

    nama: str = Field(min_length=2, max_length=120, examples=["Bu Rina"])
    jenis_usaha: JenisUsaha
    nama_usaha: str | None = Field(default=None, examples=["CV Saus Lembang"])
    koordinat: Koordinat
    alamat_umum: str | None = Field(default=None, examples=["Cimahi"])
    nomor_whatsapp: str | None = Field(default=None, examples=["6281234567891"])


class ProfilResponse(BaseModel):
    id_pengguna: str
    nama: str
    peran: Peran
    koordinat: Koordinat
    alamat_umum: str | None = None
    nomor_whatsapp: str | None = None
    komoditas_utama: list[Komoditas] = Field(default_factory=list)
    jenis_usaha: JenisUsaha | None = None
    nama_usaha: str | None = None
    # PRD A-04: present only once transaction history exists.
    reputasi: RingkasanReputasi | None = None


class PendaftaranResponse(ProfilResponse):
    """Registration also hands back the MVP access token.

    Returning a credential in a response body is fine for this build and not
    for a real one -- see terra/core/security.py.
    """

    token_akses: str


class PerbaruiLokasiRequest(BaseModel):
    koordinat: Koordinat
    alamat_umum: str | None = None
