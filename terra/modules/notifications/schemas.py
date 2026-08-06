"""HTTP shapes for Epic H."""

from __future__ import annotations

from pydantic import BaseModel, Field


class NotifikasiResponse(BaseModel):
    id_notifikasi: str
    jenis: str
    judul: str
    isi: str
    data: dict = Field(default_factory=dict)
    mendesak: bool
    status_kirim: str = Field(
        description=(
            "'tercatat' selama pengiriman push masih placeholder -- notifikasi "
            "tersimpan dan dapat dibaca lewat API, tapi tidak dikirim ke perangkat. "
            "Lihat modules/notifications/pengirim.py."
        )
    )
    waktu_dibuat: str
    waktu_dibaca: str | None = None
