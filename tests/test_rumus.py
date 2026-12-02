"""Unit test rumus. Angka acuan = contoh perhitungan manual Bab III (Tabel 3.9–3.11, Subbab 3.8.3)."""
import numpy as np
import pandas as pd
import pytest

from analysis.forecast import evaluasi_sku, ma_forecast, mae, mape, pilih_parameter, rmse, ses_forecast
from analysis.inventory import hitung_persediaan
from analysis.kpi import bulan_lengkap_terakhir, hitung_kpi, pertumbuhan
from analysis.pareto import pareto_abc

# Penjualan bulanan SKU 100113 (Jun 2024 – Jul 2026), sumber: data valid BigSeller
SKU_100113 = [4, 6, 7, 21, 9, 8, 11, 13, 17, 9, 19, 33, 26, 34, 35, 33, 32, 30, 19, 15,
              28, 26, 13, 15, 26, 23]


def test_ma_contoh_bab3():
    f = ma_forecast(SKU_100113, 2)
    # Feb 2026 = (19 + 15)/2 = 17 ; Agu 2026 = (26 + 23)/2 = 24,5
    assert f[20] == pytest.approx(17.0)
    assert f[26] == pytest.approx(24.5)
    assert np.isnan(f[0]) and np.isnan(f[1])


def test_ses_contoh_bab3():
    f = ses_forecast(SKU_100113, 0.6)
    assert f[0] == SKU_100113[0]  # F1 = A1
    assert f[19] == pytest.approx(23.792, abs=1e-3)   # Jan 2026
    assert f[20] == pytest.approx(18.517, abs=1e-3)   # Feb 2026 = 0,6*15 + 0,4*23,792
    assert f[26] == pytest.approx(22.626, abs=1e-3)   # Agu 2026


def test_mae_mape_contoh_bab3():
    a = SKU_100113[20:]
    assert mae(a, ma_forecast(SKU_100113, 2)[20:26]) == pytest.approx(8.083, abs=1e-3)
    assert mae(a, ses_forecast(SKU_100113, 0.6)[20:26]) == pytest.approx(6.207, abs=1e-3)
    m, nol = mape(a, ma_forecast(SKU_100113, 2)[20:26])
    assert m == pytest.approx(41.885, abs=1e-3) and nol == 0
    assert mape(a, ses_forecast(SKU_100113, 0.6)[20:26])[0] == pytest.approx(32.759, abs=1e-3)


def test_mape_aktual_nol():
    m, nol = mape([0, 0, 2], [1, 1, 1])
    assert m == pytest.approx(50.0) and nol == 2
    assert mape([0, 0], [1, 1]) == (None, 2)


def test_pemilihan_parameter_tabel_3_10():
    n, alpha, gma, gses = pilih_parameter(SKU_100113[:20])
    assert (n, alpha) == (2, 0.6)
    assert gma[2] == pytest.approx(5.972, abs=1e-3)
    assert gses[0.6] == pytest.approx(5.527, abs=1e-3)


def test_evaluasi_dan_sigma():
    h = evaluasi_sku(SKU_100113, 6)
    assert h["metode"] == "SES"
    assert h["ramalan_berikut"] == pytest.approx(22.626, abs=1e-3)
    assert h["sigma_galat"] == pytest.approx(7.352, abs=1e-3) and h["n_galat"] == 25
    assert rmse([1, 2], [1, 4]) == pytest.approx(np.sqrt(2))


def test_persediaan_contoh_bab3():
    r = hitung_persediaan(22.626, 31, 7.352, 30, 0.95, 30, stok=20)
    assert r["d_harian"] == pytest.approx(0.730, abs=1e-3)
    assert (r["safety_stock"], r["reorder_point"], r["stok_target"]) == (13, 35, 56)
    assert (r["status"], r["jumlah_pesan"]) == ("Pesan", 36)
    assert hitung_persediaan(22.626, 31, 7.352, 30)["status"] == "Parameter belum lengkap"
    assert hitung_persediaan(22.626, 31, 7.352, 30, stok=100)["status"] == "Aman"


def test_sensitivitas_tabel_4_8():
    rop = {(sl, L): hitung_persediaan(22.626, 31, 7.352, L, sl)["reorder_point"]
           for sl in (0.90, 0.95, 0.99) for L in (14, 30, 45)}
    assert rop == {(0.9, 14): 17, (0.9, 30): 32, (0.9, 45): 45, (0.95, 14): 19, (0.95, 30): 35,
                   (0.95, 45): 48, (0.99, 14): 22, (0.99, 30): 40, (0.99, 45): 54}


def test_pareto_pelintas_batas():
    df = pd.DataFrame({"produk_key": [1, 2, 3, 4], "sku": list("abcd"), "nama_produk": list("ABCD"),
                       "subtotal": [50, 29, 15, 6], "jumlah": [1, 1, 1, 1]})
    p = pareto_abc(df)
    # kumulatif: 50, 79, 94, 100 -> sebelum: 0, 50, 79, 94 -> A, A, A(79<80), B(94<95)
    assert list(p["kelas"]) == ["A", "A", "A", "B"]
    assert p["persen_kumulatif"].iloc[-1] == pytest.approx(100)


def test_kpi():
    df = pd.DataFrame({"subtotal": [100, 50, 30], "jumlah": [2, 1, 1], "kunci_pesanan": ["S|1", "S|1", "T|1"]})
    k = hitung_kpi(df)
    assert (k["gmv"], k["unit"], k["pesanan"], k["aov"]) == (180, 4, 2, 90)
    assert pertumbuhan(120, 100) == pytest.approx(20) and pertumbuhan(5, 0) is None


def test_bulan_lengkap_terakhir():
    assert str(bulan_lengkap_terakhir(pd.Timestamp("2026-08-11 22:10"))) == "2026-07"
    assert str(bulan_lengkap_terakhir(pd.Timestamp("2026-07-31 09:00"))) == "2026-07"
