"""Demo seed data.

Run with `python -m scripts.init_db --seed`.

WHAT THIS EXISTS FOR
    PRD §15 flags two cold-start risks: buyer-side data is entirely seeded
    (§3.3), and the reputation system "may look empty in demo" because it has
    no data until real transactions accumulate. This file answers both, so the
    whole flow -- upload → classify → recommend → match → notify -- is
    demonstrable through /docs without typing anything in first.

GEOGRAPHY
    Everything sits around Lembang / Bandung Barat, spread 5-30 km apart. The
    spread is deliberate: some buyers fall inside a 20 km radius and some do
    not, so radius filtering visibly does something rather than matching
    everyone.

REPUTATION
    Transactions and reports are inserted as raw events, then the reputation
    figures are recomputed by the real TrustService -- not hand-written. Seed
    data that bypassed the scoring code would be able to show numbers the
    application itself can never produce.

    The result is a spread worth looking at: one farmer with a clean record,
    one with a confirmed mismatch report against them, and one buyer with a
    cancellation. PRD F-06's acceptance criteria are about exactly that
    contrast being visible.
"""

from __future__ import annotations

import logging

from psycopg import AsyncConnection
from psycopg.types.json import Jsonb

logger = logging.getLogger(__name__)

TABEL = [
    "riwayat_aktivitas",
    "pos_komunitas",
    "notifikasi",
    "laporan_ketidaksesuaian",
    "transaksi",
    "kecocokan",
    "reputasi",
    "permintaan_pembeli",
    "penawaran_petani",
    "klasifikasi",
    "profil_pembeli",
    "profil_petani",
    "pengguna",
]

# --------------------------------------------------------------------------
# Users
# --------------------------------------------------------------------------
PETANI = [
    {
        "id_pengguna": "usr_petani_1",
        "nama": "Pak Dedi Supriadi",
        "nomor_whatsapp": "6281234500001",
        "token_akses": "demo-petani-1",
        "latitude": -6.8118,
        "longitude": 107.6175,
        "alamat_umum": "Lembang, Bandung Barat",
        "komoditas_utama": ["tomat", "wortel"],
    },
    {
        "id_pengguna": "usr_petani_2",
        "nama": "Bu Siti Nurhayati",
        "nomor_whatsapp": "6281234500002",
        "token_akses": "demo-petani-2",
        "latitude": -6.7833,
        "longitude": 107.5667,
        "alamat_umum": "Cisarua, Bandung Barat",
        "komoditas_utama": ["kentang", "daun"],
    },
]

PEMBELI = [
    {
        "id_pengguna": "usr_pembeli_1",
        "nama": "Rina Marlina",
        "nama_usaha": "CV Saus Lembang",
        "jenis_usaha": "pengolah_pangan",
        "nomor_whatsapp": "6281234500011",
        "token_akses": "demo-pembeli-1",
        "latitude": -6.8167,
        "longitude": 107.5667,
        "alamat_umum": "Parongpong, Bandung Barat",
    },
    {
        "id_pengguna": "usr_pembeli_2",
        "nama": "Asep Kurnia",
        "nama_usaha": "Peternakan Sapi Mandiri",
        "jenis_usaha": "peternak",
        "nomor_whatsapp": "6281234500012",
        "token_akses": "demo-pembeli-2",
        "latitude": -6.7900,
        "longitude": 107.5800,
        "alamat_umum": "Cisarua, Bandung Barat",
    },
    {
        "id_pengguna": "usr_pembeli_3",
        "nama": "Hendra Wijaya",
        "nama_usaha": "Kompos Hijau Cimahi",
        "jenis_usaha": "produsen_kompos",
        "nomor_whatsapp": "6281234500013",
        "token_akses": "demo-pembeli-3",
        "latitude": -6.8722,
        "longitude": 107.5425,
        "alamat_umum": "Cimahi Utara",
    },
    {
        "id_pengguna": "usr_pembeli_4",
        "nama": "Maya Lestari",
        "nama_usaha": "Keripik Kentang Padalarang",
        "jenis_usaha": "pengolah_pangan",
        "nomor_whatsapp": "6281234500014",
        "token_akses": "demo-pembeli-4",
        "latitude": -6.8419,
        "longitude": 107.4794,
        "alamat_umum": "Padalarang, Bandung Barat",
    },
    {
        "id_pengguna": "usr_pembeli_5",
        "nama": "Budi Santoso",
        "nama_usaha": "Jus Segar Bandung",
        "jenis_usaha": "pengolah_pangan",
        "nomor_whatsapp": "6281234500015",
        "token_akses": "demo-pembeli-5",
        "latitude": -6.9500,
        "longitude": 107.5900,
        "alamat_umum": "Bandung Kota",
    },
    {
        "id_pengguna": "usr_pembeli_6",
        "nama": "Tono Hartono",
        "nama_usaha": "Pakan Ternak Subang",
        "jenis_usaha": "peternak",
        "nomor_whatsapp": "6281234500016",
        "token_akses": "demo-pembeli-6",
        "latitude": -6.5713,
        "longitude": 107.7600,
        "alamat_umum": "Subang",
    },
]

# --------------------------------------------------------------------------
# Active buyer demands (PRD E-01). These are what a newly published farmer
# offer gets checked against, so the reverse flow fires on the first try.
# --------------------------------------------------------------------------
PERMINTAAN = [
    {
        "id_permintaan": "pmt_saus_tomat",
        "id_pembeli": "usr_pembeli_1",
        "jenis_usaha": "pengolah_pangan",
        "komoditas_dicari": ["tomat"],
        "kondisi_diterima": ["K0", "K1", "K2"],
        "keparahan_maksimal": "sedang",
        "volume_minimum": 50,
        "volume_dibutuhkan": 800,
        "radius_maksimal": 25,
        "harga_min": 2000,
        "harga_max": 3500,
    },
    {
        "id_permintaan": "pmt_pakan_sapi",
        "id_pembeli": "usr_pembeli_2",
        "jenis_usaha": "peternak",
        "komoditas_dicari": ["tomat", "jagung", "daun"],
        "kondisi_diterima": ["K0", "K1", "K2", "K3", "K4", "K5", "K6"],
        "keparahan_maksimal": "berat",
        "volume_minimum": 20,
        "volume_dibutuhkan": 1000,
        "radius_maksimal": 30,
        "harga_min": 500,
        "harga_max": 1200,
    },
    {
        "id_permintaan": "pmt_kompos",
        "id_pembeli": "usr_pembeli_3",
        "jenis_usaha": "produsen_kompos",
        "komoditas_dicari": ["tomat", "kentang", "wortel", "jagung", "daun"],
        "kondisi_diterima": ["K0", "K1", "K2", "K3", "K4", "K5", "K6"],
        "keparahan_maksimal": "berat",
        "volume_minimum": 100,
        "volume_dibutuhkan": 2000,
        "radius_maksimal": 40,
        "harga_min": 200,
        "harga_max": 450,
    },
    {
        # volume_minimum is high on purpose: a small offer gets filtered out
        # here and the API says so, which demonstrates PRD D-04.
        "id_permintaan": "pmt_keripik",
        "id_pembeli": "usr_pembeli_4",
        "jenis_usaha": "pengolah_pangan",
        "komoditas_dicari": ["kentang"],
        "kondisi_diterima": ["K0", "K1", "K2"],
        "keparahan_maksimal": "sedang",
        "volume_minimum": 200,
        "volume_dibutuhkan": 1500,
        "radius_maksimal": 30,
        "harga_min": 2500,
        "harga_max": 4500,
    },
    {
        # Tight severity ceiling: bruised-but-light passes, anything worse
        # does not. Demonstrates the severity filter independently of radius.
        "id_permintaan": "pmt_jus_wortel",
        "id_pembeli": "usr_pembeli_5",
        "jenis_usaha": "pengolah_pangan",
        "komoditas_dicari": ["wortel"],
        "kondisi_diterima": ["K0", "K1", "K2"],
        "keparahan_maksimal": "ringan",
        "volume_minimum": 50,
        "volume_dibutuhkan": 600,
        "radius_maksimal": 20,
        "harga_min": 1800,
        "harga_max": 3200,
    },
]

_FOTO = [
    {
        "url": "https://media.terra.invalid/penawaran/202608/contoh-seed.jpg",
        "waktu_ambil": "2026-08-01T07:30:00+07:00",
        "latitude": -6.8118,
        "longitude": 107.6175,
    }
]

# --------------------------------------------------------------------------
# Historical offers -- already routed, they exist to hang transactions off.
# --------------------------------------------------------------------------
PENAWARAN = [
    {
        "id_penawaran": "pnw_riwayat_1",
        "id_petani": "usr_petani_1",
        "pemicu": "cacat_mutu",
        "komoditas": "tomat",
        "jenis_kondisi": ["K2"],
        "tingkat_keparahan": "sedang",
        "skor_keyakinan": 0.88,
        "metode_klasifikasi": "otomatis",
        "volume": 150,
        "lama_sejak_panen": 1,
        "kondisi_penyimpanan": "tertutup",
        "sisa_jendela_hari": 5,
        "mendesak": False,
        "latitude": -6.8118,
        "longitude": 107.6175,
        "status": "tersalurkan",
    },
    {
        "id_penawaran": "pnw_riwayat_2",
        "id_petani": "usr_petani_1",
        "pemicu": "kelebihan_pasokan",
        "komoditas": "tomat",
        "jenis_kondisi": ["K0"],
        "tingkat_keparahan": "tidak_ada",
        "skor_keyakinan": 0.94,
        "metode_klasifikasi": "otomatis",
        "volume": 200,
        "lama_sejak_panen": 0,
        "kondisi_penyimpanan": "tertutup",
        "sisa_jendela_hari": 8,
        "mendesak": False,
        "latitude": -6.8118,
        "longitude": 107.6175,
        "status": "tersalurkan",
    },
    {
        # Self-reported: the offer behind the confirmed mismatch report below.
        "id_penawaran": "pnw_riwayat_3",
        "id_petani": "usr_petani_2",
        "pemicu": "cacat_mutu",
        "komoditas": "kentang",
        "jenis_kondisi": ["K1"],
        "tingkat_keparahan": "ringan",
        "skor_keyakinan": None,
        "metode_klasifikasi": "manual_dilaporkan_sendiri",
        "volume": 300,
        "lama_sejak_panen": 4,
        "kondisi_penyimpanan": "tertutup",
        "sisa_jendela_hari": 40,
        "mendesak": False,
        "latitude": -6.7833,
        "longitude": 107.5667,
        "status": "tersalurkan",
    },
    {
        "id_penawaran": "pnw_riwayat_4",
        "id_petani": "usr_petani_2",
        "pemicu": "kelebihan_pasokan",
        "komoditas": "daun",
        "jenis_kondisi": ["K0"],
        "tingkat_keparahan": "tidak_ada",
        "skor_keyakinan": 0.91,
        "metode_klasifikasi": "otomatis",
        "volume": 120,
        "lama_sejak_panen": 1,
        "kondisi_penyimpanan": "terbuka",
        "sisa_jendela_hari": 1,
        "mendesak": True,
        "latitude": -6.7833,
        "longitude": 107.5667,
        "status": "tersalurkan",
    },
    {
        # Left active so the community board and the offer list are not empty
        # before anyone has published anything.
        "id_penawaran": "pnw_aktif_1",
        "id_petani": "usr_petani_2",
        "pemicu": "kelebihan_pasokan",
        "komoditas": "daun",
        "jenis_kondisi": ["K0"],
        "tingkat_keparahan": "tidak_ada",
        "skor_keyakinan": 0.89,
        "metode_klasifikasi": "otomatis",
        "volume": 80,
        "lama_sejak_panen": 1,
        "kondisi_penyimpanan": "terbuka",
        "sisa_jendela_hari": 1,
        "mendesak": True,
        "latitude": -6.7833,
        "longitude": 107.5667,
        "status": "baru",
    },
    {
        # The damaged-produce demo case, and the one that exercises the
        # severity-`berat` half of the rule base (WOR-K1-K2-BERAT).
        #
        # Tuned so the matching filters visibly do work rather than either
        # matching everyone or nobody:
        #   pmt_kompos      accepts any commodity/severity, 100 kg minimum
        #                   -> MATCHES at 120 kg
        #   pmt_jus_wortel  wants wortel but caps severity at `ringan`
        #                   -> REJECTED, "keparahan melebihi batas pembeli"
        # A judge therefore sees the higher-paying juice buyer correctly
        # excluded because the carrots are too damaged, with the reason stated
        # (PRD D acceptance criteria, NF-06).
        #
        # sisa_jendela_hari/mendesak are what the app itself computes for
        # wortel + terbuka + 2 days + berat (7 - 2 - 3 = 2, threshold 2).
        "id_penawaran": "pnw_aktif_2",
        "id_petani": "usr_petani_1",
        "pemicu": "cacat_mutu",
        "komoditas": "wortel",
        "jenis_kondisi": ["K2"],
        "tingkat_keparahan": "berat",
        "skor_keyakinan": 0.86,
        "metode_klasifikasi": "otomatis",
        "volume": 120,
        "lama_sejak_panen": 2,
        "kondisi_penyimpanan": "terbuka",
        "sisa_jendela_hari": 2,
        "mendesak": True,
        "latitude": -6.8118,
        "longitude": 107.6175,
        "status": "baru",
    },
]

# --------------------------------------------------------------------------
# Transactions -- the event source for both reputation directions (PRD F-06).
# --------------------------------------------------------------------------
TRANSAKSI = [
    {
        "id_transaksi": "trx_riwayat_1",
        "id_penawaran": "pnw_riwayat_1",
        "id_petani": "usr_petani_1",
        "id_pembeli": "usr_pembeli_1",
        "komoditas": "tomat",
        "volume": 150,
        "nilai_total": 450_000,
        "status": "selesai",
        "rating_untuk_petani": 5,
        "rating_untuk_pembeli": 4,
    },
    {
        "id_transaksi": "trx_riwayat_2",
        "id_penawaran": "pnw_riwayat_2",
        "id_petani": "usr_petani_1",
        "id_pembeli": "usr_pembeli_2",
        "komoditas": "tomat",
        "volume": 200,
        "nilai_total": 240_000,
        "status": "selesai",
        "rating_untuk_petani": 4,
        "rating_untuk_pembeli": 5,
    },
    {
        "id_transaksi": "trx_riwayat_3",
        "id_penawaran": "pnw_riwayat_3",
        "id_petani": "usr_petani_2",
        "id_pembeli": "usr_pembeli_4",
        "komoditas": "kentang",
        "volume": 300,
        "nilai_total": 900_000,
        "status": "selesai",
        "rating_untuk_petani": 3,
        "rating_untuk_pembeli": 4,
    },
    {
        "id_transaksi": "trx_riwayat_4",
        "id_penawaran": "pnw_riwayat_4",
        "id_petani": "usr_petani_2",
        "id_pembeli": "usr_pembeli_3",
        "komoditas": "daun",
        "volume": 120,
        "nilai_total": 150_000,
        "status": "selesai",
        "rating_untuk_petani": 5,
        "rating_untuk_pembeli": 5,
    },
    {
        # The buyer-side accountability case (PRD F-06): an agreed deal pulled
        # by the buyer. This is the interview finding the reverse flow exists
        # to answer, so the demo needs one on record.
        "id_transaksi": "trx_batal_1",
        "id_penawaran": "pnw_riwayat_2",
        "id_petani": "usr_petani_1",
        "id_pembeli": "usr_pembeli_6",
        "komoditas": "tomat",
        "volume": 180,
        "nilai_total": 216_000,
        "status": "dibatalkan_pembeli",
        "rating_untuk_petani": None,
        "rating_untuk_pembeli": None,
    },
]

# --------------------------------------------------------------------------
# Mismatch reports (PRD F-04, F-05)
# --------------------------------------------------------------------------
LAPORAN = [
    {
        # Confirmed -> drops usr_petani_2's description accuracy to 50%.
        "id_laporan": "lpr_terkonfirmasi_1",
        "id_transaksi": "trx_riwayat_3",
        "id_pelapor": "usr_pembeli_4",
        "id_terlapor": "usr_petani_2",
        "kondisi_diklaim": ["K1"],
        "kondisi_ditemukan": ["K1", "K3"],
        "catatan": "Sekitar 20% kentang sudah busuk sebagian, tidak disebutkan saat penawaran.",
        "status": "terkonfirmasi",
    },
    {
        # Pending -> visible on the profile, does not move the score yet.
        "id_laporan": "lpr_menunggu_1",
        "id_transaksi": "trx_riwayat_1",
        "id_pelapor": "usr_pembeli_1",
        "id_terlapor": "usr_petani_1",
        "kondisi_diklaim": ["K2"],
        "kondisi_ditemukan": ["K2", "K4"],
        "catatan": "Sebagian tomat lebih matang dari perkiraan. Masih terpakai.",
        "status": "menunggu",
    },
]

POS_KOMUNITAS = [
    {
        "id_pos": "pos_demo_1",
        "id_penulis": "usr_petani_1",
        "wilayah": "Lembang, Bandung Barat",
        "isi": (
            "Panen tomat minggu ini melimpah, harga pasar turun. Kalau ada yang "
            "punya kontak pengolah saus selain CV Saus Lembang, boleh dibagi."
        ),
    },
    {
        "id_pos": "pos_demo_2",
        "id_penulis": "usr_petani_2",
        "wilayah": "Cisarua, Bandung Barat",
        "isi": (
            "Sayuran daun cepat layu kalau disimpan terbuka. Saya biasanya "
            "langsung tawarkan ke peternak kalau lewat 2 hari."
        ),
    },
]


# ==========================================================================
async def jalankan(conn: AsyncConnection, *, bersihkan: bool = True) -> dict:
    """Insert the demo dataset. Returns a summary for the caller to print."""
    if bersihkan:
        await _kosongkan(conn)

    async with conn.cursor() as cur:
        for p in PETANI:
            await cur.execute(
                """
                INSERT INTO pengguna (id_pengguna, nama, peran, nomor_whatsapp,
                                      token_akses, latitude, longitude, alamat_umum)
                VALUES (%(id_pengguna)s, %(nama)s, 'petani', %(nomor_whatsapp)s,
                        %(token_akses)s, %(latitude)s, %(longitude)s, %(alamat_umum)s)
                """,
                p,
            )
            await cur.execute(
                "INSERT INTO profil_petani (id_pengguna, komoditas_utama) VALUES (%s, %s)",
                (p["id_pengguna"], p["komoditas_utama"]),
            )

        for b in PEMBELI:
            await cur.execute(
                """
                INSERT INTO pengguna (id_pengguna, nama, peran, nomor_whatsapp,
                                      token_akses, latitude, longitude, alamat_umum)
                VALUES (%(id_pengguna)s, %(nama)s, 'pembeli', %(nomor_whatsapp)s,
                        %(token_akses)s, %(latitude)s, %(longitude)s, %(alamat_umum)s)
                """,
                b,
            )
            await cur.execute(
                """
                INSERT INTO profil_pembeli (id_pengguna, jenis_usaha, nama_usaha)
                VALUES (%s, %s, %s)
                """,
                (b["id_pengguna"], b["jenis_usaha"], b["nama_usaha"]),
            )

        for pn in PENAWARAN:
            await cur.execute(
                """
                INSERT INTO penawaran_petani (
                    id_penawaran, id_petani, pemicu, komoditas, citra, jenis_kondisi,
                    tingkat_keparahan, skor_keyakinan, metode_klasifikasi, volume,
                    lama_sejak_panen, kondisi_penyimpanan, sisa_jendela_hari,
                    mendesak, latitude, longitude, status
                ) VALUES (
                    %(id_penawaran)s, %(id_petani)s, %(pemicu)s, %(komoditas)s,
                    %(citra)s, %(jenis_kondisi)s, %(tingkat_keparahan)s,
                    %(skor_keyakinan)s, %(metode_klasifikasi)s, %(volume)s,
                    %(lama_sejak_panen)s, %(kondisi_penyimpanan)s,
                    %(sisa_jendela_hari)s, %(mendesak)s, %(latitude)s,
                    %(longitude)s, %(status)s
                )
                """,
                {**pn, "citra": Jsonb(_FOTO)},
            )

        for pm in PERMINTAAN:
            await cur.execute(
                """
                INSERT INTO permintaan_pembeli (
                    id_permintaan, id_pembeli, jenis_usaha, komoditas_dicari,
                    kondisi_diterima, keparahan_maksimal, volume_minimum,
                    volume_dibutuhkan, radius_maksimal, harga_min, harga_max,
                    latitude, longitude
                )
                SELECT %(id_permintaan)s, %(id_pembeli)s, %(jenis_usaha)s,
                       %(komoditas_dicari)s, %(kondisi_diterima)s,
                       %(keparahan_maksimal)s, %(volume_minimum)s,
                       %(volume_dibutuhkan)s, %(radius_maksimal)s,
                       %(harga_min)s, %(harga_max)s, u.latitude, u.longitude
                  FROM pengguna u WHERE u.id_pengguna = %(id_pembeli)s
                """,
                pm,
            )

        for t in TRANSAKSI:
            await cur.execute(
                """
                INSERT INTO transaksi (
                    id_transaksi, id_penawaran, id_petani, id_pembeli, komoditas,
                    volume, nilai_total, status, rating_untuk_petani,
                    rating_untuk_pembeli, waktu_selesai
                ) VALUES (
                    %(id_transaksi)s, %(id_penawaran)s, %(id_petani)s,
                    %(id_pembeli)s, %(komoditas)s, %(volume)s, %(nilai_total)s,
                    %(status)s, %(rating_untuk_petani)s, %(rating_untuk_pembeli)s,
                    CASE WHEN %(status)s = 'selesai' THEN now() ELSE NULL END
                )
                """,
                t,
            )

        for lp in LAPORAN:
            await cur.execute(
                """
                INSERT INTO laporan_ketidaksesuaian (
                    id_laporan, id_transaksi, id_pelapor, id_terlapor,
                    kondisi_diklaim, kondisi_ditemukan, catatan, foto_pembanding, status
                ) VALUES (
                    %(id_laporan)s, %(id_transaksi)s, %(id_pelapor)s,
                    %(id_terlapor)s, %(kondisi_diklaim)s, %(kondisi_ditemukan)s,
                    %(catatan)s, %(foto_pembanding)s, %(status)s
                )
                """,
                {**lp, "foto_pembanding": Jsonb(_FOTO)},
            )

        for pos in POS_KOMUNITAS:
            await cur.execute(
                """
                INSERT INTO pos_komunitas (id_pos, id_penulis, wilayah, isi)
                VALUES (%(id_pos)s, %(id_penulis)s, %(wilayah)s, %(isi)s)
                """,
                pos,
            )

    jumlah_reputasi = await _segarkan_reputasi(conn)

    return {
        "petani": len(PETANI),
        "pembeli": len(PEMBELI),
        "penawaran": len(PENAWARAN),
        "permintaan_aktif": len(PERMINTAAN),
        "transaksi": len(TRANSAKSI),
        "laporan": len(LAPORAN),
        "pos_komunitas": len(POS_KOMUNITAS),
        "reputasi_dihitung": jumlah_reputasi,
    }


async def _kosongkan(conn: AsyncConnection) -> None:
    async with conn.cursor() as cur:
        await cur.execute(
            f"TRUNCATE {', '.join(TABEL)} RESTART IDENTITY CASCADE"
        )


async def _segarkan_reputasi(conn: AsyncConnection) -> int:
    """Recompute reputation through the real service, not by hand.

    If the trust module has been deleted the seed still succeeds -- there is
    simply no reputation to compute, which is the correct outcome.
    """
    try:
        from terra.modules.trust.ports import PenawaranKosong, PenggunaKosong
        from terra.modules.trust.repository import TrustRepository
        from terra.modules.trust.service import TrustService
    except ImportError:
        logger.warning("Modul trust tidak ada -- lewati perhitungan reputasi.")
        return 0

    servis = TrustService(
        conn, TrustRepository(conn), PenggunaKosong(), PenawaranKosong()
    )

    jumlah = 0
    for pengguna in [*PETANI, *PEMBELI]:
        ringkasan = await servis.ringkasan(pengguna["id_pengguna"])
        if ringkasan is not None:
            await TrustRepository(conn).simpan_reputasi(ringkasan)
            jumlah += 1
    return jumlah
