"""Analisis Pareto ABC berbasis GMV per SKU (Persamaan 2.4–2.5)."""
import numpy as np
import pandas as pd

import config


def pareto_abc(df: pd.DataFrame, batas_a: float = config.BATAS_A, batas_b: float = config.BATAS_B) -> pd.DataFrame:
    """df: penjualan valid produk (tanpa kemasan/TANPA-SKU) pada periode Pareto.
    Kelas ditentukan dari kumulatif SEBELUM SKU: SKU yang melewati batas 80% tetap kelas A."""
    g = (df.groupby(["produk_key", "sku", "nama_produk"], as_index=False)
         .agg(gmv=("subtotal", "sum"), unit=("jumlah", "sum")))
    g = g[g["gmv"] > 0].sort_values(["gmv", "sku"], ascending=[False, True]).reset_index(drop=True)
    total = g["gmv"].sum()
    g["persen_kontribusi"] = g["gmv"] / total * 100 if total else 0.0
    g["persen_kumulatif"] = g["persen_kontribusi"].cumsum()
    sebelum = g["persen_kumulatif"].shift(fill_value=0.0)
    g["kelas"] = np.where(sebelum < batas_a, "A", np.where(sebelum < batas_b, "B", "C"))
    g.insert(0, "urutan", np.arange(1, len(g) + 1))
    return g


def data_produk(df_valid: pd.DataFrame) -> pd.DataFrame:
    return df_valid[(~df_valid["is_kemasan"]) & (df_valid["sku"] != config.SKU_KOSONG)]
