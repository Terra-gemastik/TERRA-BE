"""Image storage -- interface is real, implementation is a PLACEHOLDER.

=============================================================================
PLACEHOLDER #3 (the two named in the brief are the YOLO classifier and push
notifications; this one is forced by the deployment target).

Vercel functions have no writable persistent disk, and neither PRD.md nor
context.md picks an object store. Rather than guess, the storage call is
isolated behind `PenyimpananCitra` and backed by a mock that produces a
stable, plausible URL without persisting any bytes.

WHAT SWAPS IN LATER
    Write a class implementing `PenyimpananCitra.simpan()` against whichever
    store the team picks -- Vercel Blob, Cloudflare R2, S3, Supabase Storage,
    Cloudinary -- and bind it in `terra/core/deps.py::get_penyimpanan`. It
    must return a publicly readable URL string, because that URL is stored in
    `penawaran_petani.citra` and rendered by the React Native app and by
    share cards (PRD G-01).

    Nothing else changes: no caller touches bytes after handing them over.

CONSEQUENCE WHILE MOCKED
    Uploaded photos are classified in memory and then discarded. The URLs in
    API responses resolve to nothing. That is fine for the /docs demo and for
    the React Native app's development build, and it is NOT fine for a real
    pilot -- pick a store before any real farmer uploads anything.
=============================================================================
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Protocol

from terra.core.config import get_settings


class PenyimpananCitra(Protocol):
    """The contract every image store must satisfy."""

    async def simpan(self, berkas: bytes, nama_asli: str, tipe_konten: str) -> str:
        """Persist one image and return a publicly readable URL."""
        ...


class PenyimpananMock:
    """Returns a deterministic fake URL. Stores nothing. See module docstring."""

    async def simpan(self, berkas: bytes, nama_asli: str, tipe_konten: str) -> str:
        settings = get_settings()
        # Deterministic in the image content, so re-uploading the same photo
        # during a demo yields the same URL instead of a new random one.
        sidik = hashlib.sha256(berkas).hexdigest()[:16]
        akhiran = "png" if "png" in tipe_konten.lower() else "jpg"
        tanggal = datetime.now(timezone.utc).strftime("%Y%m")
        return f"{settings.media_base_url}/{tanggal}/{sidik}.{akhiran}"
