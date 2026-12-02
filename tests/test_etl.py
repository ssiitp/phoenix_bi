"""Uji ETL pada file asli (BB07–BB09) dan kecocokan hasil analisis dengan Bab IV."""
import pandas as pd
from sqlalchemy import text

from tests.conftest import DATA_DIR, FILES


def _hitung(e):
    with e.connect() as c:
        return c.execute(text("SELECT COUNT(*), COALESCE(SUM(subtotal),0)::float FROM fakta_penjualan")).one()


def test_etl_rekonsiliasi_ulang_rollback_dan_analisis(engine_uji):
    from analysis.run_all import jalankan_analisis
    from etl.loader import run_etl
    from etl.reader import read_file, validate
    e = engine_uji
    raws = {f: read_file(DATA_DIR / f) for f in FILES}
    for f, raw in raws.items():
        assert validate(raw)[0]
        r = run_etl(e, raw, f)
        assert r["status"] == "BERHASIL" and r["selisih_baris"] == 0 and r["selisih_nilai"] == 0
    assert _hitung(e) == (2675, 733548894.0)                      # BB07
    with e.connect() as c:                                          # log mencatat total sumber = dimuat + ditolak
        log = c.execute(text("""SELECT SUM(total_subtotal_sumber)::float, SUM(total_subtotal_dimuat)::float,
                                       SUM(total_subtotal_ditolak)::float FROM etl_batch""")).one()
    assert log == (733548894.0, 733548894.0, 0.0)

    r = run_etl(e, raws["sales2025.xlsx"], "sales2025.xlsx")      # BB08: unggah ulang
    assert r["pesanan_diganti"] == 1320 and _hitung(e) == (2675, 733548894.0)

    r = run_etl(e, raws["sales2024.xlsx"], "uji_gagal.xlsx", _uji_gagal=True)  # BB09: rollback
    assert r["status"] == "GAGAL" and _hitung(e) == (2675, 733548894.0)
    with e.connect() as c:
        assert c.execute(text("SELECT status FROM etl_batch ORDER BY etl_batch_id DESC LIMIT 1")).scalar() == "GAGAL"
        kolom = {x[0] for x in c.execute(text(
            "SELECT column_name FROM information_schema.columns WHERE table_schema='dm_penjualan'"))}
    assert not {"nama_pembeli", "nomor_telepon", "alamat_lengkap"} & kolom

    h = jalankan_analisis(e)
    assert h["kelas_a"] == 8 and h["diramal"] == 5
    with e.connect() as c:
        kls = dict(c.execute(text("SELECT kelas, COUNT(*) FROM hasil_abc GROUP BY kelas")).all())
        ev = pd.read_sql(text("""SELECT d.sku, e.metode, e.mae_uji::float AS mae FROM evaluasi_peramalan e
                                 JOIN dim_produk d USING (produk_key) WHERE e.terpilih"""), c)
        rk = pd.read_sql(text("""SELECT d.sku, r.safety_stock, r.reorder_point, r.stok_target
                                 FROM rekomendasi_persediaan r JOIN dim_produk d USING (produk_key)"""), c)
    assert kls == {"A": 8, "B": 8, "C": 8}
    sel = dict(zip(ev["sku"], ev["metode"]))
    assert sel["100113"] == "SES" and sel["100139"] == "MA" and sel["100140"] == "SES"
    rk = rk.set_index("sku")
    assert tuple(rk.loc["100113"]) == (13, 35, 56)
    assert tuple(rk.loc["100139"]) == (21, 43, 65)
    assert tuple(rk.loc["100140"]) == (14, 38, 61)
