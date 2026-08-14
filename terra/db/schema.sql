-- =========================================================================
-- TERRA -- database schema
-- =========================================================================
-- Single source of truth for the database. Applied by `python -m
-- scripts.init_db`. Idempotent: safe to run repeatedly.
--
-- Table names and column names are Indonesian, matching PRD §8 and §9 field
-- for field, per context.md "Naming Convention".
--
-- Each table is OWNED by exactly one module -- marked below. Owning means:
-- that module's repository is the only code that writes it. Other modules
-- read what they need through service ports, never by querying someone
-- else's table.
--
-- DELIBERATELY ABSENT: `basis_pengetahuan_penyaluran` from PRD §9. The
-- recommendation rule base lives in `config/rule_base.yaml` instead, because
-- it has to be editable by non-engineers on the team without a migration or a
-- deploy (PRD C-04, context.md "Known Open Gaps").
--
-- ALSO DELIBERATELY ABSENT: anything to do with transport cost, shipping
-- tariffs, net-value-after-shipping, or shipment consolidation. Out of scope
-- per PRD §3.2 -- and PRD §8 already strips `status_konsolidasi`,
-- `id_grup_konsolidasi` and `menanggung_ongkos` from the entity definitions.
-- If a column like that shows up here, someone has re-added a cut feature.
-- =========================================================================


-- ---------------------------------------------------------------- core ---
-- Identity. Referenced by every module; written by `onboarding`, read
-- directly by `core/security.py` (the only table core touches).
CREATE TABLE IF NOT EXISTS pengguna (
    id_pengguna     TEXT PRIMARY KEY,
    nama            TEXT NOT NULL,
    peran           TEXT NOT NULL CHECK (peran IN ('petani', 'pembeli')),
    nomor_whatsapp  TEXT,
    -- MVP auth only; see terra/core/security.py.
    token_akses     TEXT UNIQUE,
    latitude        DOUBLE PRECISION NOT NULL,
    longitude       DOUBLE PRECISION NOT NULL,
    -- Coarse, human-readable location ("Lembang, Bandung Barat"). Share cards
    -- show this instead of exact coordinates (PRD G-01).
    alamat_umum     TEXT,
    waktu_dibuat    TIMESTAMPTZ NOT NULL DEFAULT now()
);


-- ---------------------------------------------------------- onboarding ---
-- PRD A-02
CREATE TABLE IF NOT EXISTS profil_petani (
    id_pengguna      TEXT PRIMARY KEY REFERENCES pengguna(id_pengguna) ON DELETE CASCADE,
    komoditas_utama  TEXT[] NOT NULL DEFAULT '{}'
);

-- PRD A-03
CREATE TABLE IF NOT EXISTS profil_pembeli (
    id_pengguna   TEXT PRIMARY KEY REFERENCES pengguna(id_pengguna) ON DELETE CASCADE,
    jenis_usaha   TEXT NOT NULL CHECK (jenis_usaha IN (
                      'pengolah_pangan', 'peternak', 'produsen_kompos', 'lainnya')),
    nama_usaha    TEXT
);


-- ------------------------------------------------------ classification ---
-- One classification run. Kept separate from the offer because a farmer may
-- classify a photo and never publish an offer, and because the confidence
-- distribution here is what PRD §12 wants to track over time.
CREATE TABLE IF NOT EXISTS klasifikasi (
    id_klasifikasi          TEXT PRIMARY KEY,
    id_petani               TEXT REFERENCES pengguna(id_pengguna) ON DELETE SET NULL,
    komoditas               TEXT NOT NULL,
    pemicu                  TEXT NOT NULL,
    jenis_kondisi           TEXT[] NOT NULL,
    tingkat_keparahan       TEXT NOT NULL,
    -- NULL for self-reported classifications: a confidence number would be
    -- meaningless there, and a fake 1.0 would read as "the model was certain".
    -- Consumers key off metode_klasifikasi instead (PRD F-03).
    skor_keyakinan          DOUBLE PRECISION,
    metode_klasifikasi      TEXT NOT NULL,
    label_bahasa            TEXT NOT NULL,          -- PRD B-08 plain language
    butuh_konfirmasi_manual BOOLEAN NOT NULL DEFAULT FALSE,  -- PRD B-06
    -- Raw detections, YOLO-shaped: [{kelas, keyakinan, kotak:[x,y,w,h]}, ...]
    deteksi                 JSONB NOT NULL DEFAULT '[]',
    -- [{url, waktu_ambil, latitude, longitude}, ...] -- PRD B-02
    citra                   JSONB NOT NULL DEFAULT '[]',
    -- PRD F-02: photo geotag inconsistent with the farmer's registered
    -- location. A flag for review, never an automatic rejection.
    geotag_mencurigakan     BOOLEAN NOT NULL DEFAULT FALSE,
    -- TRUE while results come from the mock classifier. Makes it impossible
    -- to mistake seeded/demo output for real model output later.
    sumber_placeholder      BOOLEAN NOT NULL DEFAULT TRUE,
    waktu_dibuat            TIMESTAMPTZ NOT NULL DEFAULT now()
);


-- ------------------------------------------------------------ listings ---
-- PRD §8 `PenawaranPetani`
CREATE TABLE IF NOT EXISTS penawaran_petani (
    id_penawaran        TEXT PRIMARY KEY,
    id_petani           TEXT NOT NULL REFERENCES pengguna(id_pengguna) ON DELETE CASCADE,
    id_klasifikasi      TEXT REFERENCES klasifikasi(id_klasifikasi) ON DELETE SET NULL,
    pemicu              TEXT NOT NULL CHECK (pemicu IN ('cacat_mutu', 'kelebihan_pasokan')),
    komoditas           TEXT NOT NULL CHECK (komoditas IN (
                            'tomat', 'kentang', 'wortel', 'jagung', 'daun')),
    citra               JSONB NOT NULL DEFAULT '[]',
    jenis_kondisi       TEXT[] NOT NULL,
    tingkat_keparahan   TEXT NOT NULL CHECK (tingkat_keparahan IN (
                            'tidak_ada', 'ringan', 'sedang', 'berat')),
    skor_keyakinan      DOUBLE PRECISION,
    metode_klasifikasi  TEXT NOT NULL CHECK (metode_klasifikasi IN (
                            'otomatis', 'manual_dilaporkan_sendiri')),
    volume              DOUBLE PRECISION NOT NULL CHECK (volume > 0),   -- kg
    lama_sejak_panen    INTEGER,                                        -- PRD B-09
    kondisi_penyimpanan TEXT CHECK (kondisi_penyimpanan IN (
                            'terbuka', 'tertutup', 'berpendingin')),
    -- Computed shelf-life estimate (PRD H-02). A date lookup, not logistics.
    sisa_jendela_hari   INTEGER,
    mendesak            BOOLEAN NOT NULL DEFAULT FALSE,
    latitude            DOUBLE PRECISION NOT NULL,
    longitude           DOUBLE PRECISION NOT NULL,
    status              TEXT NOT NULL DEFAULT 'baru' CHECK (status IN (
                            'baru', 'dicocokkan', 'tersalurkan', 'kedaluwarsa')),
    waktu_dibuat        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_penawaran_status ON penawaran_petani (status, komoditas);
CREATE INDEX IF NOT EXISTS idx_penawaran_petani ON penawaran_petani (id_petani);

-- PRD §8 `PermintaanPembeli`
CREATE TABLE IF NOT EXISTS permintaan_pembeli (
    id_permintaan       TEXT PRIMARY KEY,
    id_pembeli          TEXT NOT NULL REFERENCES pengguna(id_pengguna) ON DELETE CASCADE,
    jenis_usaha         TEXT NOT NULL,
    komoditas_dicari    TEXT[] NOT NULL,
    kondisi_diterima    TEXT[] NOT NULL,
    keparahan_maksimal  TEXT NOT NULL CHECK (keparahan_maksimal IN (
                            'tidak_ada', 'ringan', 'sedang', 'berat')),
    volume_minimum      DOUBLE PRECISION NOT NULL DEFAULT 0,   -- kg, PRD D-04
    volume_dibutuhkan   DOUBLE PRECISION NOT NULL,             -- kg
    radius_maksimal     INTEGER NOT NULL DEFAULT 50,           -- km, PRD D-02
    -- Price the BUYER offers per kg of produce (PRD E-01 `rentang_harga`).
    -- This is demand-side pricing, not a transport cost -- see §3.2.
    harga_min           DOUBLE PRECISION,
    harga_max           DOUBLE PRECISION,
    latitude            DOUBLE PRECISION NOT NULL,
    longitude           DOUBLE PRECISION NOT NULL,
    status              TEXT NOT NULL DEFAULT 'aktif' CHECK (status IN (
                            'aktif', 'terpenuhi', 'kedaluwarsa')),
    waktu_kedaluwarsa   TIMESTAMPTZ,                           -- PRD E-04
    waktu_dibuat        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_permintaan_status ON permintaan_pembeli (status);
CREATE INDEX IF NOT EXISTS idx_permintaan_pembeli ON permintaan_pembeli (id_pembeli);


-- ------------------------------------------------------------ matching ---
-- A recorded match between an offer and a buyer. `arah` distinguishes the
-- forward flow (PRD §10.1, farmer browses buyers) from the reverse flow
-- (§10.2, new offer hits a standing demand).
CREATE TABLE IF NOT EXISTS kecocokan (
    id_kecocokan    TEXT PRIMARY KEY,
    id_penawaran    TEXT NOT NULL REFERENCES penawaran_petani(id_penawaran) ON DELETE CASCADE,
    id_permintaan   TEXT REFERENCES permintaan_pembeli(id_permintaan) ON DELETE CASCADE,
    id_pembeli      TEXT NOT NULL REFERENCES pengguna(id_pengguna) ON DELETE CASCADE,
    arah            TEXT NOT NULL CHECK (arah IN ('maju', 'balik')),
    jarak_km        DOUBLE PRECISION NOT NULL,
    skor_relevansi  DOUBLE PRECISION NOT NULL,
    -- PRD NF-06: the breakdown behind the score, so any ranking can be
    -- explained rather than asserted.
    alasan          JSONB NOT NULL DEFAULT '{}',
    waktu_dibuat    TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (id_penawaran, id_permintaan)
);

CREATE INDEX IF NOT EXISTS idx_kecocokan_penawaran ON kecocokan (id_penawaran);


-- --------------------------------------------------------------- trust ---
-- Completed (or cancelled) deals. The event source for both reputation
-- directions and for the impact dashboard.
CREATE TABLE IF NOT EXISTS transaksi (
    id_transaksi        TEXT PRIMARY KEY,
    id_penawaran        TEXT REFERENCES penawaran_petani(id_penawaran) ON DELETE SET NULL,
    id_petani           TEXT NOT NULL REFERENCES pengguna(id_pengguna) ON DELETE CASCADE,
    id_pembeli          TEXT NOT NULL REFERENCES pengguna(id_pengguna) ON DELETE CASCADE,
    komoditas           TEXT NOT NULL,
    volume              DOUBLE PRECISION NOT NULL,   -- kg
    -- Produce value recovered, Rupiah. Gross value of the goods; no transport
    -- deduction is modelled anywhere (PRD §3.2).
    nilai_total         DOUBLE PRECISION NOT NULL,
    status              TEXT NOT NULL CHECK (status IN (
                            'disepakati', 'selesai', 'dibatalkan_pembeli', 'dibatalkan_petani')),
    rating_untuk_petani  INTEGER CHECK (rating_untuk_petani BETWEEN 1 AND 5),
    rating_untuk_pembeli INTEGER CHECK (rating_untuk_pembeli BETWEEN 1 AND 5),
    waktu_dibuat        TIMESTAMPTZ NOT NULL DEFAULT now(),
    waktu_selesai       TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_transaksi_petani ON transaksi (id_petani);
CREATE INDEX IF NOT EXISTS idx_transaksi_pembeli ON transaksi (id_pembeli);

-- PRD F-04
CREATE TABLE IF NOT EXISTS laporan_ketidaksesuaian (
    id_laporan        TEXT PRIMARY KEY,
    id_transaksi      TEXT NOT NULL REFERENCES transaksi(id_transaksi) ON DELETE CASCADE,
    id_pelapor        TEXT NOT NULL REFERENCES pengguna(id_pengguna) ON DELETE CASCADE,
    id_terlapor       TEXT NOT NULL REFERENCES pengguna(id_pengguna) ON DELETE CASCADE,
    kondisi_diklaim   TEXT[] NOT NULL DEFAULT '{}',
    kondisi_ditemukan TEXT[] NOT NULL DEFAULT '{}',
    catatan           TEXT,
    foto_pembanding   JSONB NOT NULL DEFAULT '[]',
    status            TEXT NOT NULL DEFAULT 'menunggu' CHECK (status IN (
                          'menunggu', 'terkonfirmasi', 'ditolak')),
    waktu_dibuat      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- PRD §8 `Reputasi`. Derived state: recomputed from transaksi +
-- laporan_ketidaksesuaian, never written by hand. PRD F-06 acceptance
-- requires scores to come from logged events rather than free-text reviews.
CREATE TABLE IF NOT EXISTS reputasi (
    id_pengguna                    TEXT PRIMARY KEY REFERENCES pengguna(id_pengguna) ON DELETE CASCADE,
    peran                          TEXT NOT NULL,
    jumlah_transaksi               INTEGER NOT NULL DEFAULT 0,
    skor_rata_rata                 DOUBLE PRECISION,
    jumlah_laporan_ketidaksesuaian INTEGER NOT NULL DEFAULT 0,  -- farmer side
    jumlah_pembatalan_sepihak      INTEGER NOT NULL DEFAULT 0,  -- buyer side
    tingkat_akurasi_deskripsi      DOUBLE PRECISION,
    waktu_diperbarui               TIMESTAMPTZ NOT NULL DEFAULT now()
);


-- ------------------------------------------------------- notifications ---
-- PRD H-01. `status_kirim` stays 'tercatat' while delivery is a placeholder;
-- a real push provider moves it to 'terkirim'/'gagal'. See
-- terra/modules/notifications/pengirim.py.
CREATE TABLE IF NOT EXISTS notifikasi (
    id_notifikasi TEXT PRIMARY KEY,
    id_penerima   TEXT NOT NULL REFERENCES pengguna(id_pengguna) ON DELETE CASCADE,
    jenis         TEXT NOT NULL,
    judul         TEXT NOT NULL,
    isi           TEXT NOT NULL,
    data          JSONB NOT NULL DEFAULT '{}',
    mendesak      BOOLEAN NOT NULL DEFAULT FALSE,
    status_kirim  TEXT NOT NULL DEFAULT 'tercatat' CHECK (status_kirim IN (
                      'tercatat', 'terkirim', 'gagal')),
    waktu_dibuat  TIMESTAMPTZ NOT NULL DEFAULT now(),
    waktu_dibaca  TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_notifikasi_penerima ON notifikasi (id_penerima, waktu_dibuat DESC);


-- ----------------------------------------------------------- community ---
-- PRD G-03. A passive coordination surface. PRD G-04 is a constraint, not a
-- feature: no shipment-pooling logic is built on top of this, ever.
CREATE TABLE IF NOT EXISTS pos_komunitas (
    id_pos       TEXT PRIMARY KEY,
    id_penulis   TEXT NOT NULL REFERENCES pengguna(id_pengguna) ON DELETE CASCADE,
    wilayah      TEXT NOT NULL,
    isi          TEXT NOT NULL,
    waktu_dibuat TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_pos_wilayah ON pos_komunitas (wilayah, waktu_dibuat DESC);


-- ------------------------------------------------- open-data venues ---
-- Places a farmer can take harvest to when no buyer is registered nearby:
-- pasar, peternakan, compost yards. Owned by `matching`.
--
-- Filled ON DEMAND from OpenStreetMap the first time anyone asks about an
-- area, not shipped as a fixed list. A pre-built file only ever covered the
-- region it was generated for, which meant a farmer outside it saw nothing.
--
-- LICENCE: OpenStreetMap under ODbL. Attribution is mandatory wherever these
-- rows are displayed, and the API carries it in the response. Deliberately NO
-- contact columns -- a small business's number in Indonesia is usually a
-- personal number, which is personal data under UU 27/2022. Contacts enter
-- through consent, never a scraper.
CREATE TABLE IF NOT EXISTS tempat_penyaluran (
    id_tempat       TEXT PRIMARY KEY,
    nama            TEXT NOT NULL,
    jenis_usaha     TEXT NOT NULL CHECK (jenis_usaha IN
                        ('pengolah_pangan', 'peternak', 'produsen_kompos', 'lainnya')),
    latitude        DOUBLE PRECISION NOT NULL,
    longitude       DOUBLE PRECISION NOT NULL,
    sumber          TEXT NOT NULL DEFAULT 'osm',
    referensi_osm   TEXT UNIQUE,
    status_verifikasi TEXT NOT NULL DEFAULT 'dari_sumber_terbuka',
    waktu_dibuat    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_tempat_posisi ON tempat_penyaluran (latitude, longitude);

-- Which areas have already been fetched, so the same region is not queried
-- against Overpass on every request. One row per successful ingest.
CREATE TABLE IF NOT EXISTS wilayah_terindeks (
    id_wilayah      TEXT PRIMARY KEY,
    latitude        DOUBLE PRECISION NOT NULL,
    longitude       DOUBLE PRECISION NOT NULL,
    radius_km       INTEGER NOT NULL,
    jumlah_tempat   INTEGER NOT NULL DEFAULT 0,
    waktu_diindeks  TIMESTAMPTZ NOT NULL DEFAULT now()
);


-- ---------------------------------------------------- core (analytics) ---
-- PRD §12 instrumentation. Append-only; read by the impact dashboard.
CREATE TABLE IF NOT EXISTS riwayat_aktivitas (
    id_aktivitas    BIGSERIAL PRIMARY KEY,
    id_pengguna     TEXT,
    jenis_peristiwa TEXT NOT NULL,
    properti        JSONB NOT NULL DEFAULT '{}',
    waktu           TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_aktivitas_jenis ON riwayat_aktivitas (jenis_peristiwa, waktu DESC);
CREATE INDEX IF NOT EXISTS idx_aktivitas_pengguna ON riwayat_aktivitas (id_pengguna, waktu DESC);
