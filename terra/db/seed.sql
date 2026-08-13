-- =========================================================================
-- TERRA -- demo seed data (GENERATED, do not edit by hand)
-- =========================================================================
-- Regenerate with:  python -m scripts.export_seed_sql
-- Source of truth:  terra/db/seed.py
--
-- Apply terra/db/schema.sql FIRST, then this file.
--
-- DESTRUCTIVE: truncates all 13 tables before inserting.
--
-- Reputation is intentionally not seeded. TrustService.ringkasan()
-- recomputes it from transaksi + laporan_ketidaksesuaian on every read,
-- so the demo shows numbers the application itself produces.
-- =========================================================================

BEGIN;

TRUNCATE riwayat_aktivitas, pos_komunitas, notifikasi, laporan_ketidaksesuaian, transaksi, kecocokan, reputasi, permintaan_pembeli, penawaran_petani, klasifikasi, profil_pembeli, profil_petani, pengguna RESTART IDENTITY CASCADE;

-- ------------------------------------------------------------- petani ---
INSERT INTO pengguna (id_pengguna, nama, peran, nomor_whatsapp, token_akses, latitude, longitude, alamat_umum)
VALUES ('usr_petani_1', 'Pak Dedi Supriadi', 'petani', '6281234500001', 'demo-petani-1', -6.8118, 107.6175, 'Lembang, Bandung Barat');
INSERT INTO profil_petani (id_pengguna, komoditas_utama)
VALUES ('usr_petani_1', '{"tomat", "wortel"}');
INSERT INTO pengguna (id_pengguna, nama, peran, nomor_whatsapp, token_akses, latitude, longitude, alamat_umum)
VALUES ('usr_petani_2', 'Bu Siti Nurhayati', 'petani', '6281234500002', 'demo-petani-2', -6.7833, 107.5667, 'Cisarua, Bandung Barat');
INSERT INTO profil_petani (id_pengguna, komoditas_utama)
VALUES ('usr_petani_2', '{"kentang", "daun"}');

-- ------------------------------------------------------------ pembeli ---
INSERT INTO pengguna (id_pengguna, nama, peran, nomor_whatsapp, token_akses, latitude, longitude, alamat_umum)
VALUES ('usr_pembeli_1', 'Rina Marlina', 'pembeli', '6281234500011', 'demo-pembeli-1', -6.8167, 107.5667, 'Parongpong, Bandung Barat');
INSERT INTO profil_pembeli (id_pengguna, jenis_usaha, nama_usaha)
VALUES ('usr_pembeli_1', 'pengolah_pangan', 'CV Saus Lembang');
INSERT INTO pengguna (id_pengguna, nama, peran, nomor_whatsapp, token_akses, latitude, longitude, alamat_umum)
VALUES ('usr_pembeli_2', 'Asep Kurnia', 'pembeli', '6281234500012', 'demo-pembeli-2', -6.79, 107.58, 'Cisarua, Bandung Barat');
INSERT INTO profil_pembeli (id_pengguna, jenis_usaha, nama_usaha)
VALUES ('usr_pembeli_2', 'peternak', 'Peternakan Sapi Mandiri');
INSERT INTO pengguna (id_pengguna, nama, peran, nomor_whatsapp, token_akses, latitude, longitude, alamat_umum)
VALUES ('usr_pembeli_3', 'Hendra Wijaya', 'pembeli', '6281234500013', 'demo-pembeli-3', -6.8722, 107.5425, 'Cimahi Utara');
INSERT INTO profil_pembeli (id_pengguna, jenis_usaha, nama_usaha)
VALUES ('usr_pembeli_3', 'produsen_kompos', 'Kompos Hijau Cimahi');
INSERT INTO pengguna (id_pengguna, nama, peran, nomor_whatsapp, token_akses, latitude, longitude, alamat_umum)
VALUES ('usr_pembeli_4', 'Maya Lestari', 'pembeli', '6281234500014', 'demo-pembeli-4', -6.8419, 107.4794, 'Padalarang, Bandung Barat');
INSERT INTO profil_pembeli (id_pengguna, jenis_usaha, nama_usaha)
VALUES ('usr_pembeli_4', 'pengolah_pangan', 'Keripik Kentang Padalarang');
INSERT INTO pengguna (id_pengguna, nama, peran, nomor_whatsapp, token_akses, latitude, longitude, alamat_umum)
VALUES ('usr_pembeli_5', 'Budi Santoso', 'pembeli', '6281234500015', 'demo-pembeli-5', -6.95, 107.59, 'Bandung Kota');
INSERT INTO profil_pembeli (id_pengguna, jenis_usaha, nama_usaha)
VALUES ('usr_pembeli_5', 'pengolah_pangan', 'Jus Segar Bandung');
INSERT INTO pengguna (id_pengguna, nama, peran, nomor_whatsapp, token_akses, latitude, longitude, alamat_umum)
VALUES ('usr_pembeli_6', 'Tono Hartono', 'pembeli', '6281234500016', 'demo-pembeli-6', -6.5713, 107.76, 'Subang');
INSERT INTO profil_pembeli (id_pengguna, jenis_usaha, nama_usaha)
VALUES ('usr_pembeli_6', 'peternak', 'Pakan Ternak Subang');

-- ---------------------------------------------------------- penawaran ---
INSERT INTO penawaran_petani (id_penawaran, id_petani, pemicu, komoditas, citra, jenis_kondisi, tingkat_keparahan, skor_keyakinan, metode_klasifikasi, volume, lama_sejak_panen, kondisi_penyimpanan, sisa_jendela_hari, mendesak, latitude, longitude, status)
VALUES ('pnw_riwayat_1', 'usr_petani_1', 'cacat_mutu', 'tomat', '[{"url": "https://media.terra.invalid/penawaran/202608/contoh-seed.jpg", "waktu_ambil": "2026-08-01T07:30:00+07:00", "latitude": -6.8118, "longitude": 107.6175}]'::jsonb, '{"K2"}', 'sedang', 0.88, 'otomatis', 150, 1, 'tertutup', 5, FALSE, -6.8118, 107.6175, 'tersalurkan');
INSERT INTO penawaran_petani (id_penawaran, id_petani, pemicu, komoditas, citra, jenis_kondisi, tingkat_keparahan, skor_keyakinan, metode_klasifikasi, volume, lama_sejak_panen, kondisi_penyimpanan, sisa_jendela_hari, mendesak, latitude, longitude, status)
VALUES ('pnw_riwayat_2', 'usr_petani_1', 'kelebihan_pasokan', 'tomat', '[{"url": "https://media.terra.invalid/penawaran/202608/contoh-seed.jpg", "waktu_ambil": "2026-08-01T07:30:00+07:00", "latitude": -6.8118, "longitude": 107.6175}]'::jsonb, '{"K0"}', 'tidak_ada', 0.94, 'otomatis', 200, 0, 'tertutup', 8, FALSE, -6.8118, 107.6175, 'tersalurkan');
INSERT INTO penawaran_petani (id_penawaran, id_petani, pemicu, komoditas, citra, jenis_kondisi, tingkat_keparahan, skor_keyakinan, metode_klasifikasi, volume, lama_sejak_panen, kondisi_penyimpanan, sisa_jendela_hari, mendesak, latitude, longitude, status)
VALUES ('pnw_riwayat_3', 'usr_petani_2', 'cacat_mutu', 'kentang', '[{"url": "https://media.terra.invalid/penawaran/202608/contoh-seed.jpg", "waktu_ambil": "2026-08-01T07:30:00+07:00", "latitude": -6.8118, "longitude": 107.6175}]'::jsonb, '{"K1"}', 'ringan', NULL, 'manual_dilaporkan_sendiri', 300, 4, 'tertutup', 40, FALSE, -6.7833, 107.5667, 'tersalurkan');
INSERT INTO penawaran_petani (id_penawaran, id_petani, pemicu, komoditas, citra, jenis_kondisi, tingkat_keparahan, skor_keyakinan, metode_klasifikasi, volume, lama_sejak_panen, kondisi_penyimpanan, sisa_jendela_hari, mendesak, latitude, longitude, status)
VALUES ('pnw_riwayat_4', 'usr_petani_2', 'kelebihan_pasokan', 'daun', '[{"url": "https://media.terra.invalid/penawaran/202608/contoh-seed.jpg", "waktu_ambil": "2026-08-01T07:30:00+07:00", "latitude": -6.8118, "longitude": 107.6175}]'::jsonb, '{"K0"}', 'tidak_ada', 0.91, 'otomatis', 120, 1, 'terbuka', 1, TRUE, -6.7833, 107.5667, 'tersalurkan');
INSERT INTO penawaran_petani (id_penawaran, id_petani, pemicu, komoditas, citra, jenis_kondisi, tingkat_keparahan, skor_keyakinan, metode_klasifikasi, volume, lama_sejak_panen, kondisi_penyimpanan, sisa_jendela_hari, mendesak, latitude, longitude, status)
VALUES ('pnw_aktif_1', 'usr_petani_2', 'kelebihan_pasokan', 'daun', '[{"url": "https://media.terra.invalid/penawaran/202608/contoh-seed.jpg", "waktu_ambil": "2026-08-01T07:30:00+07:00", "latitude": -6.8118, "longitude": 107.6175}]'::jsonb, '{"K0"}', 'tidak_ada', 0.89, 'otomatis', 80, 1, 'terbuka', 1, TRUE, -6.7833, 107.5667, 'baru');
INSERT INTO penawaran_petani (id_penawaran, id_petani, pemicu, komoditas, citra, jenis_kondisi, tingkat_keparahan, skor_keyakinan, metode_klasifikasi, volume, lama_sejak_panen, kondisi_penyimpanan, sisa_jendela_hari, mendesak, latitude, longitude, status)
VALUES ('pnw_aktif_2', 'usr_petani_1', 'cacat_mutu', 'wortel', '[{"url": "https://media.terra.invalid/penawaran/202608/contoh-seed.jpg", "waktu_ambil": "2026-08-01T07:30:00+07:00", "latitude": -6.8118, "longitude": 107.6175}]'::jsonb, '{"K2"}', 'berat', 0.86, 'otomatis', 120, 2, 'terbuka', 2, TRUE, -6.8118, 107.6175, 'baru');

-- --------------------------------------------------------- permintaan ---
-- Coordinates are copied from the buyer's own row, matching seed.py.
INSERT INTO permintaan_pembeli (id_permintaan, id_pembeli, jenis_usaha,
       komoditas_dicari, kondisi_diterima, keparahan_maksimal,
       volume_minimum, volume_dibutuhkan, radius_maksimal, harga_min,
       harga_max, latitude, longitude)
SELECT 'pmt_saus_tomat', 'usr_pembeli_1', 'pengolah_pangan',
       '{"tomat"}', '{"K0", "K1", "K2"}', 'sedang',
       50, 800, 25, 2000,
       3500, u.latitude, u.longitude
  FROM pengguna u WHERE u.id_pengguna = 'usr_pembeli_1';
INSERT INTO permintaan_pembeli (id_permintaan, id_pembeli, jenis_usaha,
       komoditas_dicari, kondisi_diterima, keparahan_maksimal,
       volume_minimum, volume_dibutuhkan, radius_maksimal, harga_min,
       harga_max, latitude, longitude)
SELECT 'pmt_pakan_sapi', 'usr_pembeli_2', 'peternak',
       '{"tomat", "jagung", "daun"}', '{"K0", "K1", "K2", "K3", "K4", "K5", "K6"}', 'berat',
       20, 1000, 30, 500,
       1200, u.latitude, u.longitude
  FROM pengguna u WHERE u.id_pengguna = 'usr_pembeli_2';
INSERT INTO permintaan_pembeli (id_permintaan, id_pembeli, jenis_usaha,
       komoditas_dicari, kondisi_diterima, keparahan_maksimal,
       volume_minimum, volume_dibutuhkan, radius_maksimal, harga_min,
       harga_max, latitude, longitude)
SELECT 'pmt_kompos', 'usr_pembeli_3', 'produsen_kompos',
       '{"tomat", "kentang", "wortel", "jagung", "daun"}', '{"K0", "K1", "K2", "K3", "K4", "K5", "K6"}', 'berat',
       100, 2000, 40, 200,
       450, u.latitude, u.longitude
  FROM pengguna u WHERE u.id_pengguna = 'usr_pembeli_3';
INSERT INTO permintaan_pembeli (id_permintaan, id_pembeli, jenis_usaha,
       komoditas_dicari, kondisi_diterima, keparahan_maksimal,
       volume_minimum, volume_dibutuhkan, radius_maksimal, harga_min,
       harga_max, latitude, longitude)
SELECT 'pmt_keripik', 'usr_pembeli_4', 'pengolah_pangan',
       '{"kentang"}', '{"K0", "K1", "K2"}', 'sedang',
       200, 1500, 30, 2500,
       4500, u.latitude, u.longitude
  FROM pengguna u WHERE u.id_pengguna = 'usr_pembeli_4';
INSERT INTO permintaan_pembeli (id_permintaan, id_pembeli, jenis_usaha,
       komoditas_dicari, kondisi_diterima, keparahan_maksimal,
       volume_minimum, volume_dibutuhkan, radius_maksimal, harga_min,
       harga_max, latitude, longitude)
SELECT 'pmt_jus_wortel', 'usr_pembeli_5', 'pengolah_pangan',
       '{"wortel"}', '{"K0", "K1", "K2"}', 'ringan',
       50, 600, 20, 1800,
       3200, u.latitude, u.longitude
  FROM pengguna u WHERE u.id_pengguna = 'usr_pembeli_5';

-- ---------------------------------------------------------- transaksi ---
INSERT INTO transaksi (id_transaksi, id_penawaran, id_petani, id_pembeli, komoditas, volume, nilai_total, status, rating_untuk_petani, rating_untuk_pembeli, waktu_selesai)
VALUES ('trx_riwayat_1', 'pnw_riwayat_1', 'usr_petani_1', 'usr_pembeli_1', 'tomat', 150, 450000, 'selesai', 5, 4, now());
INSERT INTO transaksi (id_transaksi, id_penawaran, id_petani, id_pembeli, komoditas, volume, nilai_total, status, rating_untuk_petani, rating_untuk_pembeli, waktu_selesai)
VALUES ('trx_riwayat_2', 'pnw_riwayat_2', 'usr_petani_1', 'usr_pembeli_2', 'tomat', 200, 240000, 'selesai', 4, 5, now());
INSERT INTO transaksi (id_transaksi, id_penawaran, id_petani, id_pembeli, komoditas, volume, nilai_total, status, rating_untuk_petani, rating_untuk_pembeli, waktu_selesai)
VALUES ('trx_riwayat_3', 'pnw_riwayat_3', 'usr_petani_2', 'usr_pembeli_4', 'kentang', 300, 900000, 'selesai', 3, 4, now());
INSERT INTO transaksi (id_transaksi, id_penawaran, id_petani, id_pembeli, komoditas, volume, nilai_total, status, rating_untuk_petani, rating_untuk_pembeli, waktu_selesai)
VALUES ('trx_riwayat_4', 'pnw_riwayat_4', 'usr_petani_2', 'usr_pembeli_3', 'daun', 120, 150000, 'selesai', 5, 5, now());
INSERT INTO transaksi (id_transaksi, id_penawaran, id_petani, id_pembeli, komoditas, volume, nilai_total, status, rating_untuk_petani, rating_untuk_pembeli, waktu_selesai)
VALUES ('trx_batal_1', 'pnw_riwayat_2', 'usr_petani_1', 'usr_pembeli_6', 'tomat', 180, 216000, 'dibatalkan_pembeli', NULL, NULL, NULL);

-- ------------------------------------------------------------ laporan ---
INSERT INTO laporan_ketidaksesuaian (id_laporan, id_transaksi, id_pelapor, id_terlapor, kondisi_diklaim, kondisi_ditemukan, catatan, foto_pembanding, status)
VALUES ('lpr_terkonfirmasi_1', 'trx_riwayat_3', 'usr_pembeli_4', 'usr_petani_2', '{"K1"}', '{"K1", "K3"}', 'Sekitar 20% kentang sudah busuk sebagian, tidak disebutkan saat penawaran.', '[{"url": "https://media.terra.invalid/penawaran/202608/contoh-seed.jpg", "waktu_ambil": "2026-08-01T07:30:00+07:00", "latitude": -6.8118, "longitude": 107.6175}]'::jsonb, 'terkonfirmasi');
INSERT INTO laporan_ketidaksesuaian (id_laporan, id_transaksi, id_pelapor, id_terlapor, kondisi_diklaim, kondisi_ditemukan, catatan, foto_pembanding, status)
VALUES ('lpr_menunggu_1', 'trx_riwayat_1', 'usr_pembeli_1', 'usr_petani_1', '{"K2"}', '{"K2", "K4"}', 'Sebagian tomat lebih matang dari perkiraan. Masih terpakai.', '[{"url": "https://media.terra.invalid/penawaran/202608/contoh-seed.jpg", "waktu_ambil": "2026-08-01T07:30:00+07:00", "latitude": -6.8118, "longitude": 107.6175}]'::jsonb, 'menunggu');

-- ------------------------------------------------------- pos komunitas ---
INSERT INTO pos_komunitas (id_pos, id_penulis, wilayah, isi)
VALUES ('pos_demo_1', 'usr_petani_1', 'Lembang, Bandung Barat', 'Panen tomat minggu ini melimpah, harga pasar turun. Kalau ada yang punya kontak pengolah saus selain CV Saus Lembang, boleh dibagi.');
INSERT INTO pos_komunitas (id_pos, id_penulis, wilayah, isi)
VALUES ('pos_demo_2', 'usr_petani_2', 'Cisarua, Bandung Barat', 'Sayuran daun cepat layu kalau disimpan terbuka. Saya biasanya langsung tawarkan ke peternak kalau lewat 2 hari.');

COMMIT;
