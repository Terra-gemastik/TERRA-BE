"""Notification composition -- PRD Epic H.

Composing, prioritising and persisting are real. Only the last hop to a device
is faked; see `pengirim.py`.
"""

from __future__ import annotations

from psycopg import AsyncConnection

from terra.core.domain import RingkasanPenawaran, RingkasanPermintaan
from terra.core.errors import TidakDitemukan
from terra.core.ids import PREFIX_NOTIFIKASI, buat_id

from .pengirim import Notifikasi, Pengirim
from .repository import NotifikasiRepository
from .schemas import NotifikasiResponse

JENIS_KECOCOKAN_BALIK = "kecocokan_balik"


class NotificationsService:
    def __init__(
        self,
        conn: AsyncConnection,
        repo: NotifikasiRepository,
        pengirim: Pengirim,
    ) -> None:
        self._conn = conn
        self._repo = repo
        self._pengirim = pengirim

    # -- published to other modules ---------------------------------------
    async def kirim_kecocokan(
        self,
        *,
        id_penerima: str,
        penawaran: RingkasanPenawaran,
        permintaan: RingkasanPermintaan,
        jarak_km: float,
    ) -> None:
        """PRD E-03 / H-01: a buyer's standing demand was hit by new supply."""
        notifikasi = self._susun_kecocokan(
            id_penerima=id_penerima,
            penawaran=penawaran,
            permintaan=permintaan,
            jarak_km=jarak_km,
        )
        status_kirim = await self._pengirim.kirim(notifikasi)
        await self._repo.simpan(
            id_notifikasi=notifikasi.id_notifikasi,
            id_penerima=notifikasi.id_penerima,
            jenis=notifikasi.jenis,
            judul=notifikasi.judul,
            isi=notifikasi.isi,
            data=notifikasi.data,
            mendesak=notifikasi.mendesak,
            status_kirim=status_kirim,
        )

    def _susun_kecocokan(
        self,
        *,
        id_penerima: str,
        penawaran: RingkasanPenawaran,
        permintaan: RingkasanPermintaan,
        jarak_km: float,
    ) -> Notifikasi:
        """Build the notification. Pure -- no I/O, so it can run in a loop
        before a single batched write."""
        judul = (
            f"Pasokan {penawaran.komoditas.value} {penawaran.volume:g} kg "
            f"tersedia {jarak_km:g} km dari Anda"
        )
        if penawaran.mendesak:
            # PRD H-02: urgency comes from the shelf-life window, which is a
            # date estimate -- not a logistics calculation.
            judul = "[MENDESAK] " + judul

        isi_bagian = [
            f"Kondisi: {', '.join(k.value for k in penawaran.jenis_kondisi)} "
            f"({penawaran.tingkat_keparahan.value.replace('_', ' ')}).",
            f"Sesuai permintaan Anda {permintaan.id_permintaan}.",
        ]
        if penawaran.sisa_jendela_hari is not None:
            isi_bagian.append(
                f"Perkiraan sisa waktu layak salur {penawaran.sisa_jendela_hari} hari."
            )
        if penawaran.metode_klasifikasi.value == "manual_dilaporkan_sendiri":
            # PRD F-03: self-reported condition stays flagged wherever a buyer
            # sees it, including here.
            isi_bagian.append("Kondisi dilaporkan sendiri oleh petani, bukan hasil pemeriksaan foto.")

        notifikasi = Notifikasi(
            id_notifikasi=buat_id(PREFIX_NOTIFIKASI),
            id_penerima=id_penerima,
            jenis=JENIS_KECOCOKAN_BALIK,
            judul=judul,
            isi=" ".join(isi_bagian),
            data={
                "id_penawaran": penawaran.id_penawaran,
                "id_permintaan": permintaan.id_permintaan,
                "jarak_km": jarak_km,
                "komoditas": penawaran.komoditas.value,
                "volume": penawaran.volume,
            },
            mendesak=penawaran.mendesak,
        )
        return notifikasi

    async def kirim_kecocokan_banyak(self, kiriman: list[dict]) -> int:
        """Compose and store notifications for several matches at once.

        PRD E-03 unchanged -- every matched buyer still gets exactly one
        notification with the same wording. The difference is that composing is
        pure work done up front and persistence is a single statement, instead
        of one INSERT per buyer inside `POST /penawaran`. That request also runs
        the match scan, and the round trips were pushing it past the platform's
        function timeout.
        """
        if not kiriman:
            return 0

        baris: list[dict] = []
        for k in kiriman:
            notifikasi = self._susun_kecocokan(
                id_penerima=k["id_penerima"],
                penawaran=k["penawaran"],
                permintaan=k["permintaan"],
                jarak_km=k["jarak_km"],
            )
            # The sender is a placeholder that only logs, so this stays cheap.
            # A real provider would batch or move off the request path here.
            status_kirim = await self._pengirim.kirim(notifikasi)
            baris.append(
                {
                    "id_notifikasi": notifikasi.id_notifikasi,
                    "id_penerima": notifikasi.id_penerima,
                    "jenis": notifikasi.jenis,
                    "judul": notifikasi.judul,
                    "isi": notifikasi.isi,
                    "data": notifikasi.data,
                    "mendesak": notifikasi.mendesak,
                    "status_kirim": status_kirim,
                }
            )

        await self._repo.simpan_banyak(baris)
        return len(baris)

    # -- reads -------------------------------------------------------------
    async def daftar(self, id_penerima: str) -> list[NotifikasiResponse]:
        return [self._ke_response(b) for b in await self._repo.daftar(id_penerima)]

    async def tandai_dibaca(
        self, id_notifikasi: str, id_penerima: str
    ) -> NotifikasiResponse:
        berhasil = await self._repo.tandai_dibaca(id_notifikasi, id_penerima)
        if not berhasil:
            raise TidakDitemukan(f"Notifikasi {id_notifikasi} tidak ditemukan.")
        daftar = await self._repo.daftar(id_penerima)
        baris = next(b for b in daftar if b["id_notifikasi"] == id_notifikasi)
        return self._ke_response(baris)

    def _ke_response(self, baris: dict) -> NotifikasiResponse:
        dibaca = baris.get("waktu_dibaca")
        return NotifikasiResponse(
            id_notifikasi=baris["id_notifikasi"],
            jenis=baris["jenis"],
            judul=baris["judul"],
            isi=baris["isi"],
            data=baris["data"] or {},
            mendesak=baris["mendesak"],
            status_kirim=baris["status_kirim"],
            waktu_dibuat=baris["waktu_dibuat"].isoformat(),
            waktu_dibaca=dibaca.isoformat() if dibaca else None,
        )
