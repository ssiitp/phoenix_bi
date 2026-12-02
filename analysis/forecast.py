"""Moving Average (2.6), Single Exponential Smoothing (2.7), galat dan akurasi (2.8–2.11).
Ditulis sendiri dengan NumPy agar sama persis dengan rumus di naskah."""
import numpy as np

import config


def ma_forecast(a, n: int) -> np.ndarray:
    """f[t] = ramalan untuk periode t (indeks 0..len(a)); f[len(a)] = ramalan periode berikutnya.
    f[t] = rata-rata a[t-n .. t-1]; NaN untuk t < n."""
    a = np.asarray(a, dtype=float)
    f = np.full(len(a) + 1, np.nan)
    for t in range(n, len(a) + 1):
        f[t] = a[t - n:t].mean()
    return f


def ses_forecast(a, alpha: float) -> np.ndarray:
    """F1 = A1; F(t+1) = alpha*A(t) + (1-alpha)*F(t)."""
    a = np.asarray(a, dtype=float)
    f = np.full(len(a) + 1, np.nan)
    f[0] = a[0]
    for t in range(1, len(a) + 1):
        f[t] = alpha * a[t - 1] + (1 - alpha) * f[t - 1]
    return f


def mae(aktual, ramalan) -> float:
    a, f = np.asarray(aktual, float), np.asarray(ramalan, float)
    m = ~np.isnan(f)
    return float(np.mean(np.abs(a[m] - f[m]))) if m.any() else np.nan


def mape(aktual, ramalan) -> tuple[float | None, int]:
    """MAPE hanya pada bulan aktual > 0. Mengembalikan (MAPE %, jumlah bulan nol yang dikecualikan)."""
    a, f = np.asarray(aktual, float), np.asarray(ramalan, float)
    ada = ~np.isnan(f)
    m = ada & (a > 0)
    nol = int((ada & (a == 0)).sum())
    if not m.any():
        return None, nol
    return float(np.mean(np.abs(a[m] - f[m]) / a[m]) * 100), nol


def rmse(aktual, ramalan) -> float:
    a, f = np.asarray(aktual, float), np.asarray(ramalan, float)
    m = ~np.isnan(f)
    return float(np.sqrt(np.mean((a[m] - f[m]) ** 2))) if m.any() else np.nan


def _mae_latih_ses(a_latih, alpha):
    f = ses_forecast(a_latih, alpha)[: len(a_latih)]
    return mae(a_latih[1:], f[1:])  # F1 = A1 tidak dihitung sebagai galat


def pilih_parameter(a_latih) -> tuple[int, float, dict, dict]:
    """Memilih n dan alpha dengan MAE latih terkecil (seri harus diurut kronologis)."""
    a_latih = np.asarray(a_latih, float)
    grid_ma = {n: mae(a_latih, ma_forecast(a_latih, n)[: len(a_latih)])
               for n in config.MA_N if n < len(a_latih)}
    grid_ses = {al: _mae_latih_ses(a_latih, al) for al in config.SES_ALPHA}
    n_best = min(grid_ma, key=lambda n: (grid_ma[n], n))
    a_best = min(grid_ses, key=lambda al: (round(grid_ses[al], 12), al))
    return n_best, a_best, grid_ma, grid_ses


def evaluasi_sku(a, bulan_uji: int = config.BULAN_UJI) -> dict:
    """Pembagian kronologis: latih = semua kecuali `bulan_uji` terakhir; uji = `bulan_uji` terakhir.
    Ramalan uji satu langkah ke depan dengan parameter tetap. Metode dipilih dengan MAE uji."""
    a = np.asarray(a, float)
    n_latih = len(a) - bulan_uji
    n, alpha, grid_ma, grid_ses = pilih_parameter(a[:n_latih])
    f_ma, f_ses = ma_forecast(a, n), ses_forecast(a, alpha)
    uji = slice(n_latih, len(a))
    hasil = {
        "n": n, "alpha": alpha, "grid_ma": grid_ma, "grid_ses": grid_ses, "n_latih": n_latih,
        "mae_latih_ma": grid_ma[n], "mae_latih_ses": grid_ses[alpha],
        "mae_uji_ma": mae(a[uji], f_ma[uji]), "mae_uji_ses": mae(a[uji], f_ses[uji]),
        "f_ma": f_ma, "f_ses": f_ses,
    }
    hasil["mape_uji_ma"], hasil["bulan_nol_uji"] = mape(a[uji], f_ma[uji])
    hasil["mape_uji_ses"], _ = mape(a[uji], f_ses[uji])
    hasil["metode"] = "MA" if hasil["mae_uji_ma"] <= hasil["mae_uji_ses"] else "SES"
    f = f_ma if hasil["metode"] == "MA" else f_ses
    hasil["ramalan_berikut"] = float(f[len(a)])
    m = ~np.isnan(f[: len(a)])
    if hasil["metode"] == "SES":
        m[0] = False  # F1 = A1 bukan ramalan
    hasil["sigma_galat"] = rmse(a[m], f[: len(a)][m])  # Persamaan (2.11)
    hasil["n_galat"] = int(m.sum())
    return hasil
