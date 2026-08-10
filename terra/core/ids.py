"""Human-readable identifiers.

Prefixed short ids (`pnw_3f9a1c22b4`) rather than bare UUIDs, because these
get read aloud in a demo, pasted into Swagger UI by hand, and eyeballed in
database dumps. The prefix says what you are looking at without a lookup.
"""

from __future__ import annotations

import uuid

PREFIX_PENGGUNA = "usr"
PREFIX_PENAWARAN = "pnw"
PREFIX_PERMINTAAN = "pmt"
PREFIX_KLASIFIKASI = "kls"
PREFIX_KECOCOKAN = "kcc"
PREFIX_TRANSAKSI = "trx"
PREFIX_LAPORAN = "lpr"
PREFIX_NOTIFIKASI = "ntf"
PREFIX_POS = "pos"


def buat_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"
