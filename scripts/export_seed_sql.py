"""Render the demo dataset as plain SQL, for pasting into a web SQL console.

WHY THIS EXISTS
    `scripts/init_db.py --seed` needs a database password. When Postgres is
    behind a managed integration -- e.g. the Supabase<->Vercel one, which marks
    its connection strings "Sensitive" so even the project owner cannot read
    them back -- there may be no password to hand. This renders the same demo
    data as SQL you can paste into the provider's SQL editor instead, which
    needs no credentials at all.

    Same source data as `terra/db/seed.py`, so the two cannot drift: this
    imports those lists rather than restating them.

NOTE ON REPUTATION
    `seed.py` finishes by recomputing reputation through the real TrustService.
    That step is deliberately NOT reproduced here, and does not need to be:
    `TrustService.ringkasan()` derives reputation from `transaksi` and
    `laporan_ketidaksesuaian` on every read (see `hitungan_mentah` -> `hitung`).
    The `reputasi` table is a write-through cache that nothing reads back, so
    seeding the underlying events is sufficient and the numbers stay honest.

USAGE
    python -m scripts.export_seed_sql        # -> terra/db/seed.sql
"""

from __future__ import annotations

import json
import pathlib
import sys

from terra.db.seed import (
    LAPORAN,
    PEMBELI,
    PENAWARAN,
    PERMINTAAN,
    PETANI,
    POS_KOMUNITAS,
    TABEL,
    TRANSAKSI,
    _FOTO,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
KELUARAN = REPO_ROOT / "terra" / "db" / "seed.sql"


def lit(nilai: object) -> str:
    """Render a Python value as a SQL literal."""
    if nilai is None:
        return "NULL"
    if isinstance(nilai, bool):
        return "TRUE" if nilai else "FALSE"
    if isinstance(nilai, (int, float)):
        return repr(nilai)
    if isinstance(nilai, (list, tuple)):
        if not nilai:
            return "'{}'"
        bagian = ", ".join('"' + str(v).replace('"', '\\"') + '"' for v in nilai)
        return "'{" + bagian + "}'"
    return "'" + str(nilai).replace("'", "''") + "'"


def jsonb(nilai: object) -> str:
    return "'" + json.dumps(nilai, ensure_ascii=False).replace("'", "''") + "'::jsonb"


def baris(tabel: str, kolom: list[str], nilai: list[str]) -> str:
    return (
        f"INSERT INTO {tabel} ({', '.join(kolom)})\n"
        f"VALUES ({', '.join(nilai)});"
    )


def bangun() -> str:
    keluar: list[str] = [
        "-- =========================================================================",
        "-- TERRA -- demo seed data (GENERATED, do not edit by hand)",
        "-- =========================================================================",
        "-- Regenerate with:  python -m scripts.export_seed_sql",
        "-- Source of truth:  terra/db/seed.py",
        "--",
        "-- Apply terra/db/schema.sql FIRST, then this file.",
        "--",
        "-- DESTRUCTIVE: truncates all 13 tables before inserting.",
        "--",
        "-- Reputation is intentionally not seeded. TrustService.ringkasan()",
        "-- recomputes it from transaksi + laporan_ketidaksesuaian on every read,",
        "-- so the demo shows numbers the application itself produces.",
        "-- =========================================================================",
        "",
        "BEGIN;",
        "",
        f"TRUNCATE {', '.join(TABEL)} RESTART IDENTITY CASCADE;",
        "",
        "-- ------------------------------------------------------------- petani ---",
    ]

    for p in PETANI:
        keluar.append(
            baris(
                "pengguna",
                ["id_pengguna", "nama", "peran", "nomor_whatsapp", "token_akses",
                 "latitude", "longitude", "alamat_umum"],
                [lit(p["id_pengguna"]), lit(p["nama"]), "'petani'",
                 lit(p["nomor_whatsapp"]), lit(p["token_akses"]),
                 lit(p["latitude"]), lit(p["longitude"]), lit(p["alamat_umum"])],
            )
        )
        keluar.append(
            baris(
                "profil_petani",
                ["id_pengguna", "komoditas_utama"],
                [lit(p["id_pengguna"]), lit(p["komoditas_utama"])],
            )
        )

    keluar += ["", "-- ------------------------------------------------------------ pembeli ---"]
    for b in PEMBELI:
        keluar.append(
            baris(
                "pengguna",
                ["id_pengguna", "nama", "peran", "nomor_whatsapp", "token_akses",
                 "latitude", "longitude", "alamat_umum"],
                [lit(b["id_pengguna"]), lit(b["nama"]), "'pembeli'",
                 lit(b["nomor_whatsapp"]), lit(b["token_akses"]),
                 lit(b["latitude"]), lit(b["longitude"]), lit(b["alamat_umum"])],
            )
        )
        keluar.append(
            baris(
                "profil_pembeli",
                ["id_pengguna", "jenis_usaha", "nama_usaha"],
                [lit(b["id_pengguna"]), lit(b["jenis_usaha"]), lit(b["nama_usaha"])],
            )
        )

    keluar += ["", "-- ---------------------------------------------------------- penawaran ---"]
    for pn in PENAWARAN:
        keluar.append(
            baris(
                "penawaran_petani",
                ["id_penawaran", "id_petani", "pemicu", "komoditas", "citra",
                 "jenis_kondisi", "tingkat_keparahan", "skor_keyakinan",
                 "metode_klasifikasi", "volume", "lama_sejak_panen",
                 "kondisi_penyimpanan", "sisa_jendela_hari", "mendesak",
                 "latitude", "longitude", "status"],
                [lit(pn["id_penawaran"]), lit(pn["id_petani"]), lit(pn["pemicu"]),
                 lit(pn["komoditas"]), jsonb(_FOTO), lit(pn["jenis_kondisi"]),
                 lit(pn["tingkat_keparahan"]), lit(pn["skor_keyakinan"]),
                 lit(pn["metode_klasifikasi"]), lit(pn["volume"]),
                 lit(pn["lama_sejak_panen"]), lit(pn["kondisi_penyimpanan"]),
                 lit(pn["sisa_jendela_hari"]), lit(pn["mendesak"]),
                 lit(pn["latitude"]), lit(pn["longitude"]), lit(pn["status"])],
            )
        )

    keluar += [
        "",
        "-- --------------------------------------------------------- permintaan ---",
        "-- Coordinates are copied from the buyer's own row, matching seed.py.",
    ]
    for pm in PERMINTAAN:
        keluar.append(
            "INSERT INTO permintaan_pembeli (id_permintaan, id_pembeli, jenis_usaha,\n"
            "       komoditas_dicari, kondisi_diterima, keparahan_maksimal,\n"
            "       volume_minimum, volume_dibutuhkan, radius_maksimal, harga_min,\n"
            "       harga_max, latitude, longitude)\n"
            f"SELECT {lit(pm['id_permintaan'])}, {lit(pm['id_pembeli'])}, "
            f"{lit(pm['jenis_usaha'])},\n"
            f"       {lit(pm['komoditas_dicari'])}, {lit(pm['kondisi_diterima'])}, "
            f"{lit(pm['keparahan_maksimal'])},\n"
            f"       {lit(pm['volume_minimum'])}, {lit(pm['volume_dibutuhkan'])}, "
            f"{lit(pm['radius_maksimal'])}, {lit(pm['harga_min'])},\n"
            f"       {lit(pm['harga_max'])}, u.latitude, u.longitude\n"
            f"  FROM pengguna u WHERE u.id_pengguna = {lit(pm['id_pembeli'])};"
        )

    keluar += ["", "-- ---------------------------------------------------------- transaksi ---"]
    for t in TRANSAKSI:
        selesai = "now()" if t["status"] == "selesai" else "NULL"
        keluar.append(
            baris(
                "transaksi",
                ["id_transaksi", "id_penawaran", "id_petani", "id_pembeli",
                 "komoditas", "volume", "nilai_total", "status",
                 "rating_untuk_petani", "rating_untuk_pembeli", "waktu_selesai"],
                [lit(t["id_transaksi"]), lit(t["id_penawaran"]), lit(t["id_petani"]),
                 lit(t["id_pembeli"]), lit(t["komoditas"]), lit(t["volume"]),
                 lit(t["nilai_total"]), lit(t["status"]),
                 lit(t["rating_untuk_petani"]), lit(t["rating_untuk_pembeli"]),
                 selesai],
            )
        )

    keluar += ["", "-- ------------------------------------------------------------ laporan ---"]
    for lp in LAPORAN:
        keluar.append(
            baris(
                "laporan_ketidaksesuaian",
                ["id_laporan", "id_transaksi", "id_pelapor", "id_terlapor",
                 "kondisi_diklaim", "kondisi_ditemukan", "catatan",
                 "foto_pembanding", "status"],
                [lit(lp["id_laporan"]), lit(lp["id_transaksi"]), lit(lp["id_pelapor"]),
                 lit(lp["id_terlapor"]), lit(lp["kondisi_diklaim"]),
                 lit(lp["kondisi_ditemukan"]), lit(lp["catatan"]),
                 jsonb(_FOTO), lit(lp["status"])],
            )
        )

    keluar += ["", "-- ------------------------------------------------------- pos komunitas ---"]
    for pos in POS_KOMUNITAS:
        keluar.append(
            baris(
                "pos_komunitas",
                ["id_pos", "id_penulis", "wilayah", "isi"],
                [lit(pos["id_pos"]), lit(pos["id_penulis"]), lit(pos["wilayah"]),
                 lit(pos["isi"])],
            )
        )

    keluar += ["", "COMMIT;", ""]
    return "\n".join(keluar)


def main() -> int:
    KELUARAN.write_text(bangun(), encoding="utf-8")
    jumlah = (
        len(PETANI) + len(PEMBELI) + len(PENAWARAN) + len(PERMINTAAN)
        + len(TRANSAKSI) + len(LAPORAN) + len(POS_KOMUNITAS)
    )
    print(f"{KELUARAN.relative_to(REPO_ROOT)} ditulis ({jumlah} baris data).")
    print("Terapkan terra/db/schema.sql lebih dulu, lalu berkas ini.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
