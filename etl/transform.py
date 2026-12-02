"""Transformasi data mentah menjadi baris siap muat (proses 2.3, Tabel 3.7)."""
import numpy as np
import pandas as pd

import config
from etl.mapping import map_jasa_kirim
from etl.reader import parse_tanggal


def _angka(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.replace("--", np.nan).str.replace(",", "", regex=False), errors="coerce")


def _bersih(s: pd.Series) -> pd.Series:
    return s.fillna("").astype(str).str.strip().replace("--", "")


def transform(raw: pd.DataFrame) -> pd.DataFrame:
    """Mengembalikan satu baris per item pesanan dengan kolom target dan alasan penolakan."""
    df = pd.DataFrame(index=raw.index)
    df["baris_file"] = raw.index + 2  # nomor baris di Excel (baris 1 = judul kolom)
    df["platform"] = raw["Marketplace"].map(config.PLATFORM_MAP).fillna(raw["Marketplace"])
    df["nama_toko"] = _bersih(raw["Toko Marketplace"])
    df["is_toko_phoenix"] = df["nama_toko"].isin(config.PHOENIX_STORES)
    df["no_pesanan"] = _bersih(raw["Nomor Pesanan"])
    # urutan item di dalam satu pesanan (kunci: platform + nomor pesanan + urutan baris)
    df["urutan_baris"] = df.groupby(["platform", "no_pesanan"]).cumcount() + 1
    df["waktu_pesanan"] = raw["Waktu Pesanan Dibuat"].map(parse_tanggal)
    df["status_pesanan"] = _bersih(raw["Status Pesanan"])
    df["sku"] = _bersih(raw["SKU"]).replace("", config.SKU_KOSONG)
    nama_gudang = _bersih(raw["Nama SKU Gudang"])
    nama_produk = _bersih(raw["Nama Produk"])
    df["_nama"] = np.where(nama_gudang != "", nama_gudang, nama_produk)
    # nama baku = nama yang paling sering muncul per SKU (modus Nama SKU Gudang)
    baku = df.groupby("sku")["_nama"].agg(lambda s: s.value_counts().index[0])
    df["nama_produk"] = df["sku"].map(baku).str.slice(0, 200)
    df["is_kemasan"] = nama_produk.str.contains("PACKAGING", case=False) | df["sku"].str.upper().str.startswith("EX-CB")
    df["jumlah"] = _angka(raw["Jumlah"])
    df["harga_satuan"] = _angka(raw["Harga Satuan"])
    df["subtotal"] = _angka(raw["Subtotal Produk"])
    df["jasa_kirim"] = _bersih(raw["Nama Jasa Kirim"]).replace("", "Tidak diketahui")
    peta = {j: map_jasa_kirim(j) for j in df["jasa_kirim"].unique()}
    df["ekspedisi"] = df["jasa_kirim"].map(lambda j: peta[j][0])
    df["jenis_layanan"] = df["jasa_kirim"].map(lambda j: peta[j][1])

    alasan = pd.Series("", index=df.index)
    alasan[df["no_pesanan"] == ""] += "nomor pesanan kosong; "
    alasan[df["waktu_pesanan"].isna()] += "tanggal tidak terbaca; "
    alasan[df["jumlah"].isna() | (df["jumlah"] <= 0)] += "jumlah tidak valid; "
    alasan[df["harga_satuan"].isna() | (df["harga_satuan"] < 0)] += "harga tidak valid; "
    alasan[df["subtotal"].isna() | (df["subtotal"] < 0)] += "subtotal tidak valid; "
    alasan[df["status_pesanan"] == ""] += "status kosong; "
    df["alasan_tolak"] = alasan.str.rstrip("; ")
    df["subtotal_cocok"] = np.isclose(df["subtotal"], df["jumlah"] * df["harga_satuan"])
    return df.drop(columns="_nama")
