"""Membaca file ekspor BigSeller dan memvalidasi strukturnya (proses 2.1–2.2)."""
import re

import numpy as np
import pandas as pd

KOLOM_WAJIB = [
    "Nomor Pesanan", "Status Pesanan", "Marketplace", "Toko Marketplace",
    "Waktu Pesanan Dibuat", "SKU", "Nama Produk", "Nama SKU Gudang",
    "Jumlah", "Harga Satuan", "Subtotal Produk", "Nama Jasa Kirim",
]
# Hanya kolom ini yang diambil (whitelist). Kolom data pribadi pembeli
# (Nama Pembeli, Nama Penerima, Nomor Telepon, Alamat Lengkap, dll.) tidak pernah diekstrak.
KOLOM_DIAMBIL = KOLOM_WAJIB + ["Status Marketplace", "Penandaan Pesanan", "SKU Gudang", "Waktu Pesanan Dibayar"]
JUMLAH_KOLOM_BIGSELLER = 101

BULAN = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "Mei": 5, "Jun": 6, "Jul": 7,
         "Agu": 8, "Sep": 9, "Okt": 10, "Nov": 11, "Des": 12}
_POLA_TGL = re.compile(r"^(\d{1,2}) ([A-Za-z]{3}) (\d{4}) (\d{1,2}):(\d{2})")


def parse_tanggal(nilai) -> pd.Timestamp:
    """Mengurai teks seperti '31 Des 2025 12:35' (nama bulan Indonesia)."""
    if nilai is None or (isinstance(nilai, float) and np.isnan(nilai)):
        return pd.NaT
    m = _POLA_TGL.match(str(nilai).strip())
    if not m or m.group(2) not in BULAN:
        return pd.NaT
    d, b, y, h, mi = m.groups()
    try:
        return pd.Timestamp(int(y), BULAN[b], int(d), int(h), int(mi))
    except ValueError:
        return pd.NaT


def read_file(file) -> pd.DataFrame:
    """Membaca sheet pertama, semua sel sebagai teks. Kolom data pribadi langsung dibuang."""
    df = pd.read_excel(file, sheet_name=0, dtype=str, engine="openpyxl")
    df.columns = [str(c).strip() for c in df.columns]
    df.attrs["jumlah_kolom_asli"] = len(df.columns)
    ambil = [c for c in KOLOM_DIAMBIL if c in df.columns]
    out = df[ambil].copy()
    out.attrs["jumlah_kolom_asli"] = len(df.columns)
    return out


def validate(df: pd.DataFrame) -> tuple[bool, list[str]]:
    """Mengembalikan (lolos, daftar pesan). Pesan diawali 'GAGAL' atau 'PERINGATAN'."""
    pesan = []
    hilang = [k for k in KOLOM_WAJIB if k not in df.columns]
    if hilang:
        pesan.append("GAGAL: kolom wajib tidak ditemukan: " + ", ".join(hilang))
    if df.empty:
        pesan.append("GAGAL: file tidak berisi baris data.")
    n_kolom = df.attrs.get("jumlah_kolom_asli", len(df.columns))
    if n_kolom != JUMLAH_KOLOM_BIGSELLER:
        pesan.append(f"PERINGATAN: file berisi {n_kolom} kolom (format BigSeller acuan: {JUMLAH_KOLOM_BIGSELLER}).")
    if not hilang and not df.empty:
        tgl = df["Waktu Pesanan Dibuat"].map(parse_tanggal)
        n_gagal = int(tgl.isna().sum())
        if n_gagal == len(df):
            pesan.append("GAGAL: tidak ada tanggal 'Waktu Pesanan Dibuat' yang dapat dibaca.")
        elif n_gagal:
            pesan.append(f"PERINGATAN: {n_gagal} baris memiliki tanggal tidak terbaca dan akan ditolak.")
        mp = set(df["Marketplace"].dropna().unique()) - {"Shopee", "TikTok"}
        if mp:
            pesan.append("PERINGATAN: nilai Marketplace tidak dikenal: " + ", ".join(sorted(mp)))
    lolos = not any(p.startswith("GAGAL") for p in pesan)
    return lolos, pesan
