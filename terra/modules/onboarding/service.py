"""Onboarding logic -- PRD Epic A.

No FastAPI imports here on purpose: the service is callable from a script, a
test, or a different transport without change.
"""

from __future__ import annotations

import secrets

from terra.core.domain import (
    JenisUsaha,
    Komoditas,
    Koordinat,
    Peran,
    RingkasanPengguna,
)
from terra.core.errors import TidakDitemukan
from terra.core.ids import PREFIX_PENGGUNA, buat_id

from .ports import PortReputasi
from .repository import PenggunaRepository
from .schemas import PendaftaranResponse, ProfilResponse


class OnboardingService:
    def __init__(self, repo: PenggunaRepository, reputasi: PortReputasi) -> None:
        self._repo = repo
        self._reputasi = reputasi

    # -- writes ------------------------------------------------------------
    async def daftar_petani(
        self,
        *,
        nama: str,
        koordinat: Koordinat,
        komoditas_utama: list[Komoditas],
        alamat_umum: str | None,
        nomor_whatsapp: str | None,
    ) -> PendaftaranResponse:
        id_pengguna = buat_id(PREFIX_PENGGUNA)
        token = secrets.token_urlsafe(24)

        await self._repo.buat_pengguna(
            id_pengguna=id_pengguna,
            nama=nama,
            peran=Peran.petani,
            latitude=koordinat.latitude,
            longitude=koordinat.longitude,
            alamat_umum=alamat_umum,
            nomor_whatsapp=nomor_whatsapp,
            token_akses=token,
        )
        await self._repo.buat_profil_petani(id_pengguna, komoditas_utama)

        profil = await self.profil(id_pengguna)
        return PendaftaranResponse(**profil.model_dump(), token_akses=token)

    async def daftar_pembeli(
        self,
        *,
        nama: str,
        jenis_usaha: JenisUsaha,
        nama_usaha: str | None,
        koordinat: Koordinat,
        alamat_umum: str | None,
        nomor_whatsapp: str | None,
    ) -> PendaftaranResponse:
        id_pengguna = buat_id(PREFIX_PENGGUNA)
        token = secrets.token_urlsafe(24)

        await self._repo.buat_pengguna(
            id_pengguna=id_pengguna,
            nama=nama,
            peran=Peran.pembeli,
            latitude=koordinat.latitude,
            longitude=koordinat.longitude,
            alamat_umum=alamat_umum,
            nomor_whatsapp=nomor_whatsapp,
            token_akses=token,
        )
        await self._repo.buat_profil_pembeli(id_pengguna, jenis_usaha, nama_usaha)

        profil = await self.profil(id_pengguna)
        return PendaftaranResponse(**profil.model_dump(), token_akses=token)

    async def perbarui_lokasi(
        self, id_pengguna: str, koordinat: Koordinat, alamat_umum: str | None
    ) -> ProfilResponse:
        await self._ambil_atau_gagal(id_pengguna)
        await self._repo.perbarui_lokasi(
            id_pengguna, koordinat.latitude, koordinat.longitude, alamat_umum
        )
        return await self.profil(id_pengguna)

    # -- reads -------------------------------------------------------------
    async def profil(self, id_pengguna: str) -> ProfilResponse:
        """Full profile including the optional reputation summary (A-04)."""
        pengguna = await self._ambil_atau_gagal(id_pengguna)
        reputasi = await self._reputasi.ringkasan(id_pengguna)
        return ProfilResponse(
            id_pengguna=pengguna.id_pengguna,
            nama=pengguna.nama,
            peran=pengguna.peran,
            koordinat=pengguna.koordinat,
            alamat_umum=pengguna.alamat_umum,
            nomor_whatsapp=pengguna.nomor_whatsapp,
            komoditas_utama=pengguna.komoditas_utama,
            jenis_usaha=pengguna.jenis_usaha,
            nama_usaha=pengguna.nama_usaha,
            reputasi=reputasi,
        )

    async def daftar(self, peran: Peran | None = None) -> list[RingkasanPengguna]:
        return await self._repo.daftar(peran)

    # -- published to other modules ---------------------------------------
    async def ambil(self, id_pengguna: str) -> RingkasanPengguna | None:
        """Port method. Returns None rather than raising -- callers decide."""
        return await self._repo.ambil(id_pengguna)

    async def ambil_banyak(self, ids: list[str]) -> dict[str, RingkasanPengguna]:
        """Port method. Batched so matching does not fan out N queries."""
        return await self._repo.ambil_banyak(ids)

    # -- internal ----------------------------------------------------------
    async def _ambil_atau_gagal(self, id_pengguna: str) -> RingkasanPengguna:
        pengguna = await self._repo.ambil(id_pengguna)
        if pengguna is None:
            raise TidakDitemukan(f"Pengguna {id_pengguna} tidak ditemukan.")
        return pengguna
