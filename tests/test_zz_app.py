"""Uji antarmuka dengan streamlit.testing (BB01–BB03, BB05, BB06, BB10–BB16).
Dijalankan setelah test_etl.py (basis data uji sudah berisi data)."""
import os
from pathlib import Path

import pytest
from sqlalchemy import text

from tests.conftest import DATA_DIR


@pytest.fixture(scope="module")
def app_env(engine_uji):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
    from auth.auth import create_user
    from database.db import get_engine
    get_engine.cache_clear()
    create_user(engine_uji, "pemilik", "rahasia123")
    with engine_uji.begin() as c:
        c.execute(text("DELETE FROM parameter_persediaan"))
    from analysis.run_all import jalankan_analisis
    jalankan_analisis(engine_uji)
    yield engine_uji


def _app():
    from streamlit.testing.v1 import AppTest
    return AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py"), default_timeout=90)


def test_bb01_bb02_bb03_login(app_env):
    at = _app()
    at.run()
    assert at.title == [] and at.text_input[0].label == "Username"            # BB03: belum login -> halaman login
    at.text_input[0].input("pemilik"); at.text_input[1].input("salah"); at.button[0].click(); at.run()
    assert "Username atau password salah." in [e.value for e in at.error]    # BB02
    at.text_input[1].input("rahasia123"); at.button[0].click(); at.run()
    assert at.title[0].value == "Ringkasan" and not at.exception             # BB01


def test_bb05_validasi_kolom():
    from etl.reader import read_file, validate
    raw = read_file(DATA_DIR / "sales2024.xlsx").drop(columns=["Subtotal Produk"])
    lolos, pesan = validate(raw)
    assert not lolos and any("Subtotal Produk" in p for p in pesan)


def test_bb06_rerun_tidak_menjalankan_etl(app_env):
    with app_env.connect() as c:
        n0 = c.execute(text("SELECT COUNT(*) FROM etl_batch")).scalar()
    at = _app(); at.session_state["pengguna"] = "pemilik"; at.run()
    at.switch_page("views/manajemen_data.py"); at.run()
    at.switch_page("views/ringkasan.py"); at.run()
    with app_env.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM etl_batch")).scalar() == n0


def test_bb10_bb11_kpi_dan_filter(app_env):
    at = _app(); at.session_state["pengguna"] = "pemilik"; at.run()
    from datetime import date
    at.sidebar.date_input[0].set_value((date(2024, 2, 23), date(2026, 7, 31))); at.run()
    m = {x.label: x for x in at.metric}
    assert m["Nilai penjualan (GMV)"].help.endswith("Rp643.621.934") and m["Unit terjual"].value == "2.580"  # BB11
    at.sidebar.multiselect[1].select("TikTok Shop"); at.run()
    m = {x.label: x for x in at.metric}
    assert m["Nilai penjualan (GMV)"].help.endswith("Rp131.022.574") and m["Jumlah pesanan"].value == "575"  # BB10


def test_bb12_bb13_bb14_bb15_halaman_analisis(app_env):
    at = _app(); at.session_state["pengguna"] = "pemilik"; at.run()
    at.switch_page("views/analisis_produk.py"); at.run()
    assert [x.value for x in at.metric] == ["8 SKU", "8 SKU", "8 SKU"]           # BB12
    at.switch_page("views/prediksi.py"); at.run()
    m = {x.label: x.value for x in at.metric}
    diramal = int(m["Perlu pesan sekarang"]) + int(m["Stok masih aman"]) + int(m["Isi stok dulu"])
    assert diramal == 5 and m["Belum bisa diperkirakan"] == "3"                         # BB14
    assert m["Isi stok dulu"] == "5"                                                    # BB15
    ev = next(d.value for d in at.dataframe if "MAE uji" in d.value.columns).set_index("Metode")
    assert round(ev.loc["MA", "MAE uji"], 3) == 8.083 and round(ev.loc["SES", "MAE uji"], 3) == 6.207  # BB13
    assert ev.loc["SES", "Terpilih"] == "✔"


def test_tren_produk(app_env):
    at = _app(); at.session_state["pengguna"] = "pemilik"; at.run()
    at.switch_page("views/tren_produk.py"); at.run()
    assert not at.exception and at.title[0].value == "Tren produk"
    assert len(at.dataframe[0].value) == 10
    at.select_slider[0].set_value(3); at.run()
    assert len(at.dataframe[0].value) == 3 and len(at.multiselect(key="pilih_produk").value) == 3
    at.select_slider[0].set_value(20); at.run()
    assert not at.exception and len(at.dataframe[0].value) == 20


def test_bb16_parameter_stok(app_env):
    with app_env.begin() as c:
        c.execute(text("""INSERT INTO parameter_persediaan(produk_key, stok_saat_ini, lead_time_hari, tingkat_layanan)
                          SELECT produk_key, 20, 30, 0.95 FROM dim_produk WHERE sku='100113'"""))
    from analysis.run_all import jalankan_analisis
    jalankan_analisis(app_env)
    from components.ui import hapus_cache
    hapus_cache()
    at = _app(); at.session_state["pengguna"] = "pemilik"; at.run()
    at.switch_page("views/prediksi.py"); at.run()
    t = next(d.value for d in at.dataframe if "Batas pesan ulang" in d.value.columns).set_index("SKU")
    r = t.loc["100113"]
    assert (r["Stok cadangan"], r["Batas pesan ulang"], r["Stok ideal setelah pesan"], r["Saran jumlah pesan"],
            r["Status"]) == (13, 35, 56, 36, "🔴 Perlu pesan sekarang")
    # kartu rincian SKU langsung terlihat (tanpa expander)
    sb = next(s for s in at.selectbox if s.label == "Pilih produk")
    assert "100113" in sb.options[sb.index]                                              # SKU bawaan
    import re
    body = next(x.proto.body for x in at.get("html") if 'class="rc"' in x.proto.body)
    teks = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<style>.*?</style>", "", body, flags=re.S)))
    assert re.search(r"MAE uji MA \(n = \d+\) 8,083 ", teks)                             # MA tanpa ✔
    assert re.search(r"MAE uji SES \(α = [\d,]+\) ✔ 6,207 ", teks)
    assert "22,626" in teks
    assert re.search(r"Safety stock 13 .* ROP 35 .* Stok target 56 .* Jumlah pesan 36 ", teks)
