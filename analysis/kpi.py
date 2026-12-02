"""KPI penjualan: GMV (2.1), AOV (2.2), pertumbuhan (2.3)."""
import pandas as pd


def hitung_kpi(df: pd.DataFrame) -> dict:
    """df: baris penjualan valid. Jumlah pesanan = pesanan unik (platform + nomor pesanan)."""
    gmv = float(df["subtotal"].sum()) if len(df) else 0.0
    pesanan = int(df["kunci_pesanan"].nunique()) if len(df) else 0
    return {"gmv": gmv, "unit": int(df["jumlah"].sum()) if len(df) else 0,
            "pesanan": pesanan, "aov": gmv / pesanan if pesanan else 0.0}


def pertumbuhan(sekarang: float, sebelumnya: float) -> float | None:
    """Persamaan (2.3). None jika periode sebelumnya bernilai nol."""
    if not sebelumnya:
        return None
    return (sekarang - sebelumnya) / sebelumnya * 100


def kpi_bulanan(df: pd.DataFrame) -> pd.DataFrame:
    g = (df.groupby("bulan_periode")
         .agg(gmv=("subtotal", "sum"), unit=("jumlah", "sum"), pesanan=("kunci_pesanan", "nunique"))
         .reset_index())
    g["aov"] = g["gmv"] / g["pesanan"]
    g["bulan"] = g["bulan_periode"].astype(str)
    return g


def bulan_lengkap_terakhir(tanggal_maks: pd.Timestamp) -> pd.Period:
    """Bulan lengkap terakhir: bulan data terakhir jika tanggal terakhir = akhir bulan, selain itu bulan sebelumnya."""
    t = pd.Timestamp(tanggal_maks)
    p = t.to_period("M")
    return p if t.normalize() == p.end_time.normalize() else p - 1
