"""Data profiling file unggahan (ditampilkan sebelum ETL dijalankan)."""
import pandas as pd

import config
from etl.reader import parse_tanggal


def _num(s):
    return pd.to_numeric(s.replace("--", None), errors="coerce")


def profile(df: pd.DataFrame, sku_dikenal: set | None = None, jasa_dikenal: set | None = None) -> dict:
    tgl = df["Waktu Pesanan Dibuat"].map(parse_tanggal)
    sub = _num(df["Subtotal Produk"])
    kosong = (df.isna() | (df == "--")).sum()
    kosong = kosong[kosong > 0].sort_values(ascending=False)
    status = (df.assign(_sub=sub).groupby("Status Pesanan", dropna=False)
              .agg(baris=("_sub", "size"), subtotal=("_sub", "sum")).reset_index())
    toko = df.groupby(["Marketplace", "Toko Marketplace"], dropna=False).size().reset_index(name="baris")
    toko["toko_phoenix"] = toko["Toko Marketplace"].isin(config.PHOENIX_STORES)
    sku = df["SKU"].fillna("").replace("--", "").str.strip()
    hasil = {
        "baris": len(df),
        "kolom": df.attrs.get("jumlah_kolom_asli", df.shape[1]),
        "pesanan": int(df.groupby(["Marketplace", "Nomor Pesanan"]).ngroups),
        "tanggal_awal": tgl.min(), "tanggal_akhir": tgl.max(),
        "total_subtotal": float(sub.sum()),
        "baris_per_marketplace": df["Marketplace"].value_counts().to_dict(),
        "status": status, "toko": toko,
        "baris_toko_lain": int((~df["Toko Marketplace"].isin(config.PHOENIX_STORES)).sum()),
        "sku_unik": int(sku[sku != ""].nunique()),
        "sku_kosong": int((sku == "").sum()),
        "jasa_kirim_unik": int(df["Nama Jasa Kirim"].nunique()),
        "nilai_kosong": kosong.rename("jumlah_kosong").reset_index().rename(columns={"index": "kolom"}),
    }
    if sku_dikenal is not None:
        hasil["sku_baru"] = sorted(set(sku[sku != ""]) - sku_dikenal)
    if jasa_dikenal is not None:
        hasil["jasa_kirim_baru"] = sorted(set(df["Nama Jasa Kirim"].dropna()) - jasa_dikenal)
    return hasil
