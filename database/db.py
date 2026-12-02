"""Koneksi PostgreSQL dan fungsi bantu kueri."""
from functools import lru_cache
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

import config

SCHEMA = "dm_penjualan"
SCHEMA_FILE = Path(__file__).resolve().parent.parent / "schema.sql"


@lru_cache(maxsize=4)
def get_engine(url: str | None = None) -> Engine:
    url = url or config.get_database_url()
    return create_engine(url, pool_pre_ping=True,
                         connect_args={"options": f"-csearch_path={SCHEMA}"})


def schema_exists(engine: Engine) -> bool:
    with engine.connect() as c:
        return bool(c.execute(text(
            "SELECT 1 FROM information_schema.tables WHERE table_schema=:s AND table_name='fakta_penjualan'"),
            {"s": SCHEMA}).first())


def init_schema(engine: Engine) -> bool:
    """Membuat schema dari schema.sql bila belum ada. Mengembalikan True jika dibuat."""
    if schema_exists(engine):
        return False
    raw = engine.raw_connection()
    try:
        cur = raw.cursor()
        cur.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
        raw.commit()
    finally:
        raw.close()
    return True


def migrasi_pengguna(engine: Engine) -> None:
    """Menambah kolom peran & diubah_pada pada tabel pengguna di basis data lama. Aman dijalankan berulang:
    ALTER hanya dijalankan jika kolom/constraint belum ada, sehingga pemanggilan rutin cukup berupa SELECT ringan.
    Jika belum ada satu pun superadmin, semua akun yang ada dijadikan superadmin (akun lama, mis. 'pemilik')."""
    with engine.begin() as c:
        kolom = {r[0] for r in c.execute(text(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = current_schema() AND table_name = 'pengguna'"))}
        if "peran" not in kolom:
            c.execute(text("ALTER TABLE pengguna ADD COLUMN IF NOT EXISTS peran VARCHAR(20) NOT NULL "
                           "DEFAULT 'pengguna'"))
        if "diubah_pada" not in kolom:
            c.execute(text("ALTER TABLE pengguna ADD COLUMN IF NOT EXISTS diubah_pada TIMESTAMP NOT NULL "
                           "DEFAULT now()"))
        ada_check = c.execute(text(
            "SELECT 1 FROM pg_constraint WHERE conname = 'pengguna_peran_check' "
            "AND conrelid = to_regclass('pengguna')")).first()
        if not ada_check:
            c.execute(text("ALTER TABLE pengguna ADD CONSTRAINT pengguna_peran_check "
                           "CHECK (peran IN ('superadmin', 'pengguna'))"))
        c.execute(text("UPDATE pengguna SET peran = 'superadmin' "
                       "WHERE NOT EXISTS (SELECT 1 FROM pengguna WHERE peran = 'superadmin')"))


def migrasi_skema(engine: Engine) -> None:
    """Penyesuaian skema basis data lama agar sama dengan schema.sql. Aman dijalankan berulang.
    - etl_batch.total_subtotal_ditolak: total subtotal baris yang ditolak ETL (Subbab 3.8.4).
    - parameter_persediaan.tingkat_layanan boleh NULL (= belum diisi), sama seperti stok dan lead time."""
    with engine.begin() as c:
        kolom = {(r[0], r[1]): r[2] for r in c.execute(text(
            "SELECT table_name, column_name, is_nullable FROM information_schema.columns "
            "WHERE table_schema = current_schema() AND table_name IN ('etl_batch', 'parameter_persediaan')"))}
        if ("etl_batch", "total_subtotal_ditolak") not in kolom:
            c.execute(text("ALTER TABLE etl_batch ADD COLUMN IF NOT EXISTS total_subtotal_ditolak NUMERIC(16,2) "
                           "NOT NULL DEFAULT 0"))
        if kolom.get(("parameter_persediaan", "tingkat_layanan")) == "NO":
            c.execute(text("ALTER TABLE parameter_persediaan ALTER COLUMN tingkat_layanan DROP NOT NULL, "
                           "ALTER COLUMN tingkat_layanan DROP DEFAULT"))


def query(engine: Engine, sql: str, params: dict | None = None) -> pd.DataFrame:
    with engine.connect() as c:
        return pd.read_sql(text(sql), c, params=params or {})


def execute(engine: Engine, sql: str, params=None) -> None:
    with engine.begin() as c:
        c.execute(text(sql), params or {})


SQL_PENJUALAN = """
SELECT f.penjualan_id, f.no_pesanan, f.urutan_baris, f.waktu_pesanan, w.tanggal,
       w.tahun, w.bulan, w.hari_ke, w.nama_hari,
       p.nama_platform AS platform, p.nama_toko, p.is_toko_phoenix,
       pr.produk_key, pr.sku, pr.nama_produk, pr.brand, pr.kategori, pr.is_eksklusif, pr.is_kemasan,
       s.status_pesanan, s.is_penjualan_valid,
       k.ekspedisi, k.jenis_layanan,
       f.jumlah, f.harga_satuan::float AS harga_satuan, f.subtotal::float AS subtotal
FROM fakta_penjualan f
JOIN dim_waktu w ON w.waktu_key = f.waktu_key
JOIN dim_platform p ON p.platform_key = f.platform_key
JOIN dim_produk pr ON pr.produk_key = f.produk_key
JOIN dim_status s ON s.status_key = f.status_key
JOIN dim_pengiriman k ON k.pengiriman_key = f.pengiriman_key
WHERE p.is_toko_phoenix
"""


def load_penjualan(engine: Engine) -> pd.DataFrame:
    """Semua baris toko Phoenix (termasuk batal). Penjualan valid: is_penjualan_valid."""
    df = query(engine, SQL_PENJUALAN)
    if not df.empty:
        df["tanggal"] = pd.to_datetime(df["tanggal"])
        df["bulan_periode"] = df["tanggal"].dt.to_period("M")
        df["kunci_pesanan"] = df["platform"] + "|" + df["no_pesanan"]
    return df
