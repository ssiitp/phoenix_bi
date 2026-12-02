-- =====================================================================
-- schema.sql  -  Data mart penjualan Phoenix Gaming Store ID
-- Rancangan fisik (Bab III, Subbab 3.7). Nama tabel dan kolom di file ini
-- menjadi acuan tunggal untuk naskah, diagram star schema, dan program.
-- DBMS: PostgreSQL 16 atau lebih baru (diuji pada PostgreSQL 18.4)
-- Revisi: dim_platform menyimpan kombinasi platform + toko (penanda toko Phoenix)
-- =====================================================================
CREATE SCHEMA IF NOT EXISTS dm_penjualan;
SET search_path TO dm_penjualan;

-- ---------------------------------------------------------------------
-- 1. TABEL DIMENSI
-- ---------------------------------------------------------------------
CREATE TABLE dim_waktu (
    waktu_key       INTEGER      PRIMARY KEY,          -- format YYYYMMDD
    tanggal         DATE         NOT NULL UNIQUE,
    hari_ke         SMALLINT     NOT NULL,             -- 1 = Senin ... 7 = Minggu
    nama_hari       VARCHAR(10)  NOT NULL,
    minggu_ke       SMALLINT     NOT NULL,             -- minggu ISO
    bulan           SMALLINT     NOT NULL CHECK (bulan BETWEEN 1 AND 12),
    nama_bulan      VARCHAR(10)  NOT NULL,
    kuartal         SMALLINT     NOT NULL CHECK (kuartal BETWEEN 1 AND 4),
    tahun           SMALLINT     NOT NULL,
    is_akhir_pekan  BOOLEAN      NOT NULL
);

CREATE TABLE dim_produk (
    produk_key      SERIAL       PRIMARY KEY,
    sku             VARCHAR(60)  NOT NULL UNIQUE,      -- SKU marketplace
    nama_produk     VARCHAR(200) NOT NULL,             -- dibakukan dari Nama SKU Gudang
    brand           VARCHAR(50)  NOT NULL DEFAULT 'Belum dipetakan',
    kategori        VARCHAR(60)  NOT NULL DEFAULT 'Belum dipetakan',
    is_eksklusif    BOOLEAN      NOT NULL DEFAULT FALSE,
    is_kemasan      BOOLEAN      NOT NULL DEFAULT FALSE   -- baris kemasan, bukan produk
);

CREATE TABLE dim_platform (
    platform_key     SMALLSERIAL  PRIMARY KEY,
    nama_platform    VARCHAR(20)  NOT NULL,             -- Shopee / TikTok Shop
    nama_toko        VARCHAR(60)  NOT NULL,             -- nama toko di marketplace
    is_toko_phoenix  BOOLEAN      NOT NULL,             -- FALSE = toko lain di akun BigSeller
    CONSTRAINT uq_platform_toko UNIQUE (nama_platform, nama_toko)
);

CREATE TABLE dim_pengiriman (
    pengiriman_key        SERIAL       PRIMARY KEY,
    nama_jasa_kirim_asli  VARCHAR(100) NOT NULL UNIQUE,  -- teks asli dari BigSeller
    ekspedisi             VARCHAR(40)  NOT NULL,         -- hasil pemetaan
    jenis_layanan         VARCHAR(40)  NOT NULL
);

CREATE TABLE dim_status (
    status_key          SMALLSERIAL PRIMARY KEY,
    status_pesanan      VARCHAR(30) NOT NULL UNIQUE,     -- Status Pesanan BigSeller
    is_penjualan_valid  BOOLEAN     NOT NULL             -- FALSE hanya untuk Dibatalkan
);

-- ---------------------------------------------------------------------
-- 2. TABEL LOG ETL (dirujuk oleh tabel fakta)
-- ---------------------------------------------------------------------
CREATE TABLE etl_batch (
    etl_batch_id           SERIAL        PRIMARY KEY,
    nama_file              VARCHAR(150)  NOT NULL,
    waktu_mulai            TIMESTAMP     NOT NULL,
    waktu_selesai          TIMESTAMP,
    status                 VARCHAR(10)   NOT NULL CHECK (status IN ('BERHASIL','GAGAL')),
    baris_sumber           INTEGER       NOT NULL,
    baris_dimuat           INTEGER       NOT NULL DEFAULT 0,
    baris_ditolak          INTEGER       NOT NULL DEFAULT 0,
    pesanan_diganti        INTEGER       NOT NULL DEFAULT 0,
    total_subtotal_sumber  NUMERIC(16,2) NOT NULL,
    total_subtotal_dimuat  NUMERIC(16,2) NOT NULL DEFAULT 0,
    total_subtotal_ditolak NUMERIC(16,2) NOT NULL DEFAULT 0,
    pesan                  TEXT
);

-- ---------------------------------------------------------------------
-- 3. TABEL FAKTA  (grain: satu item produk dalam satu pesanan)
-- ---------------------------------------------------------------------
CREATE TABLE fakta_penjualan (
    penjualan_id    BIGSERIAL     PRIMARY KEY,
    platform_key    SMALLINT      NOT NULL REFERENCES dim_platform(platform_key),
    no_pesanan      VARCHAR(30)   NOT NULL,           -- degenerate dimension
    urutan_baris    SMALLINT      NOT NULL,           -- urutan item dalam pesanan
    waktu_key       INTEGER       NOT NULL REFERENCES dim_waktu(waktu_key),
    produk_key      INTEGER       NOT NULL REFERENCES dim_produk(produk_key),
    pengiriman_key  INTEGER       NOT NULL REFERENCES dim_pengiriman(pengiriman_key),
    status_key      SMALLINT      NOT NULL REFERENCES dim_status(status_key),
    etl_batch_id    INTEGER       NOT NULL REFERENCES etl_batch(etl_batch_id),
    waktu_pesanan   TIMESTAMP     NOT NULL,
    jumlah          INTEGER       NOT NULL CHECK (jumlah > 0),
    harga_satuan    NUMERIC(14,2) NOT NULL CHECK (harga_satuan >= 0),
    subtotal        NUMERIC(14,2) NOT NULL CHECK (subtotal >= 0),
    CONSTRAINT uq_fakta_baris UNIQUE (platform_key, no_pesanan, urutan_baris)
);
CREATE INDEX ix_fakta_waktu  ON fakta_penjualan(waktu_key);
CREATE INDEX ix_fakta_produk ON fakta_penjualan(produk_key);

-- ---------------------------------------------------------------------
-- 4. TABEL PARAMETER DAN HASIL ANALISIS
-- ---------------------------------------------------------------------
CREATE TABLE parameter_persediaan (
    produk_key           INTEGER      PRIMARY KEY REFERENCES dim_produk(produk_key),
    stok_saat_ini        INTEGER      CHECK (stok_saat_ini >= 0),     -- NULL = belum diisi
    lead_time_hari       SMALLINT     CHECK (lead_time_hari > 0),     -- NULL = belum diisi
    tingkat_layanan      NUMERIC(4,2)                                     -- NULL = belum diisi
                         CHECK (tingkat_layanan IN (0.90, 0.95, 0.99)),
    periode_tinjau_hari  SMALLINT     NOT NULL DEFAULT 30,
    diperbarui_pada      TIMESTAMP    NOT NULL DEFAULT now()
);

CREATE TABLE hasil_abc (
    abc_id             SERIAL        PRIMARY KEY,
    produk_key         INTEGER       NOT NULL REFERENCES dim_produk(produk_key),
    periode_awal       DATE          NOT NULL,
    periode_akhir      DATE          NOT NULL,
    gmv                NUMERIC(16,2) NOT NULL,
    unit               INTEGER       NOT NULL,
    persen_kontribusi  NUMERIC(7,3)  NOT NULL,
    persen_kumulatif   NUMERIC(7,3)  NOT NULL,
    kelas              CHAR(1)       NOT NULL CHECK (kelas IN ('A','B','C')),
    dihitung_pada      TIMESTAMP     NOT NULL DEFAULT now()
);

CREATE TABLE hasil_peramalan (
    peramalan_id   SERIAL        PRIMARY KEY,
    produk_key     INTEGER       NOT NULL REFERENCES dim_produk(produk_key),
    bulan          DATE          NOT NULL,                 -- tanggal 1 bulan tsb
    jenis_data     VARCHAR(8)    NOT NULL CHECK (jenis_data IN ('latih','uji','ramalan')),
    metode         VARCHAR(3)    NOT NULL CHECK (metode IN ('MA','SES')),
    parameter      NUMERIC(3,1)  NOT NULL,                 -- n (MA) atau alpha (SES)
    aktual         NUMERIC(10,2),                          -- NULL untuk bulan ramalan
    ramalan        NUMERIC(10,3),
    dihitung_pada  TIMESTAMP     NOT NULL DEFAULT now()
);

CREATE TABLE evaluasi_peramalan (
    evaluasi_id         SERIAL        PRIMARY KEY,
    produk_key          INTEGER       NOT NULL REFERENCES dim_produk(produk_key),
    metode              VARCHAR(3)    NOT NULL CHECK (metode IN ('MA','SES')),
    parameter           NUMERIC(3,1)  NOT NULL,
    mae_latih           NUMERIC(10,3) NOT NULL,
    mae_uji             NUMERIC(10,3) NOT NULL,
    mape_uji            NUMERIC(10,3),                    -- NULL jika semua aktual uji = 0
    bulan_nol_uji       SMALLINT      NOT NULL,           -- bulan uji yang dikecualikan dari MAPE
    terpilih            BOOLEAN       NOT NULL,
    dihitung_pada       TIMESTAMP     NOT NULL DEFAULT now()
);

CREATE TABLE rekomendasi_persediaan (
    rekomendasi_id   SERIAL        PRIMARY KEY,
    produk_key       INTEGER       NOT NULL REFERENCES dim_produk(produk_key),
    bulan_ramalan    DATE          NOT NULL,
    ramalan_bulanan  NUMERIC(10,3) NOT NULL,
    d_harian         NUMERIC(10,4) NOT NULL,
    sigma_galat      NUMERIC(10,3) NOT NULL,
    lead_time_hari   SMALLINT      NOT NULL,
    tingkat_layanan  NUMERIC(4,2)  NOT NULL,
    nilai_z          NUMERIC(4,2)  NOT NULL,
    safety_stock     INTEGER       NOT NULL,
    reorder_point    INTEGER       NOT NULL,
    stok_target      INTEGER       NOT NULL,
    stok_saat_ini    INTEGER,
    jumlah_pesan     INTEGER,
    status           VARCHAR(30)   NOT NULL,   -- Pesan / Aman / Parameter belum lengkap
    dihitung_pada    TIMESTAMP     NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------
-- 5. TABEL PENGGUNA
-- ---------------------------------------------------------------------
CREATE TABLE pengguna (
    pengguna_id    SERIAL       PRIMARY KEY,
    username       VARCHAR(30)  NOT NULL UNIQUE,
    password_hash  VARCHAR(100) NOT NULL,      -- hash bcrypt, bukan password asli
    peran          VARCHAR(20)  NOT NULL DEFAULT 'pengguna'
                   CONSTRAINT pengguna_peran_check CHECK (peran IN ('superadmin', 'pengguna')),
    dibuat_pada    TIMESTAMP    NOT NULL DEFAULT now(),
    diubah_pada    TIMESTAMP    NOT NULL DEFAULT now()
);
