"""Konfigurasi aplikasi. Kredensial dibaca dari st.secrets atau environment variable."""
import os

PHOENIX_STORES = {"Phoenix Gaming Store ID", "PHOENIX GAMING STORE"}
PLATFORM_MAP = {"Shopee": "Shopee", "TikTok": "TikTok Shop"}
SKU_KOSONG = "TANPA-SKU"
STATUS_BATAL = "Dibatalkan"

# Parameter metodologi (Bab II dan Bab III)
PARETO_BULAN = 6             # Pareto: 6 bulan lengkap terakhir (Feb–Jul 2026, sesuai Bab III)
BATAS_A, BATAS_B = 80.0, 95.0
MIN_RIWAYAT = 12             # syarat peramalan (bulan)
BULAN_UJI = 6                # data uji: 6 bulan terakhir
MA_N = [2, 3, 4, 5, 6]
SES_ALPHA = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
LEAD_TIME_DEFAULT = 30       # hari, barang eksklusif (wawancara)
PERIODE_TINJAU = 30          # T (hari)
TINGKAT_LAYANAN_DEFAULT = 0.95
NILAI_Z = {0.90: 1.28, 0.95: 1.65, 0.99: 2.33}
BULAN_NOL_PERINGATAN = 3


def get_database_url() -> str:
    try:
        import streamlit as st
        if "DATABASE_URL" in st.secrets:
            return st.secrets["DATABASE_URL"]
    except Exception:
        pass
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError(
            "DATABASE_URL belum diatur. Isi .streamlit/secrets.toml atau environment variable "
            "(contoh: postgresql+psycopg2://user:pass@localhost:5432/phoenix_bi)."
        )
    return url
