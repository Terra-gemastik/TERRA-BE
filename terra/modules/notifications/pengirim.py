"""Delivery transport -- PLACEHOLDER #2.

=============================================================================
TODO: REPLACE WITH A REAL PUSH PROVIDER
-----------------------------------------------------------------------------
WHAT THIS IS
    `PengirimLog` satisfies the `Pengirim` protocol by writing the
    notification to the `notifikasi` table and emitting a log line. It never
    reaches a device. PRD H-01 asks for a push notification; this is
    everything up to the last hop.

WHAT SWAPS IN
    Write `PengirimEkspo` (or `PengirimFCM`) implementing the same protocol:

        class PengirimEkspo:
            async def kirim(self, notifikasi: Notifikasi) -> StatusKirim:
                # POST https://exp.host/--/api/v2/push/send
                # body: {"to": token_perangkat, "title": ..., "body": ...,
                #        "data": notifikasi.data, "priority": ...}
                ...

    Bind it in `terra/core/deps.py::get_pengirim`. That is the only edit
    outside this file.

WHAT THE INTEGRATION WILL NEED
    * A device token per user. There is no column for one yet -- add
      `token_perangkat TEXT` to `pengguna` and capture it at login from the
      React Native app. This is the only schema change the swap requires.
    * Provider credentials as env vars (FCM server key / Expo access token),
      following the pattern in `core/config.py`.
    * A decision about failures: `status_kirim` already has a 'gagal' state
      for a provider rejection, and retry policy is a real design question
      once delivery actually matters.
    * PRD H-03 (urgent listings notified more prominently) is P2 and not
      built. `Notifikasi.mendesak` is already computed and stored, so the
      real sender can map it to the provider's priority field without any
      logic changes here.

WHY LOGGING IS ENOUGH FOR NOW
    Every claim the demo needs to make about notifications -- that the reverse
    match fires, that it targets the right buyer, that urgency is flagged --
    is verifiable through GET /notifikasi/saya. A half-integrated push
    provider would add credentials, device registration and failure handling
    without making any of those claims more true.
=============================================================================
"""

from __future__ import annotations

import logging
from typing import Protocol

from pydantic import BaseModel

logger = logging.getLogger("terra.notifikasi")


class Notifikasi(BaseModel):
    """One composed notification, ready to deliver."""

    id_notifikasi: str
    id_penerima: str
    jenis: str
    judul: str
    isi: str
    data: dict = {}
    mendesak: bool = False


class Pengirim(Protocol):
    async def kirim(self, notifikasi: Notifikasi) -> str:
        """Deliver it. Returns a `status_kirim` value.

        One of 'tercatat' (stored but not delivered), 'terkirim' or 'gagal'.
        """
        ...


class PengirimLog:
    """Logs and returns 'tercatat'. Delivers nothing. See module docstring."""

    async def kirim(self, notifikasi: Notifikasi) -> str:
        logger.info(
            "[NOTIFIKASI-TIRUAN] penerima=%s jenis=%s mendesak=%s judul=%r",
            notifikasi.id_penerima,
            notifikasi.jenis,
            notifikasi.mendesak,
            notifikasi.judul,
        )
        return "tercatat"
