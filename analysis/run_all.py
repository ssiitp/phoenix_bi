"""Menghitung ulang Pareto, peramalan, dan rekomendasi persediaan lalu menyimpannya ke tabel hasil.
Dipanggil setelah ETL berhasil, setelah parameter diunggah, atau lewat tombol 'Hitung ulang analisis'."""
import numpy as np
import pandas as pd
from sqlalchemy import text

import config
from analysis.forecast import evaluasi_sku
from analysis.inventory import hitung_persediaan
from analysis.kpi import bulan_lengkap_terakhir
from analysis.pareto import data_produk, pareto_abc
from database.db import load_penjualan, query


def periode_analisis(df: pd.DataFrame) -> dict:
    akhir = bulan_lengkap_terakhir(df["tanggal"].max())
    awal_data = df["bulan_periode"].min()
    return {"akhir": akhir, "awal_data": awal_data,
            "awal_pareto": max(akhir - (config.PARETO_BULAN - 1), awal_data),
            "awal_uji": akhir - (config.BULAN_UJI - 1),
            "bulan_ramalan": akhir + 1}


def deret_bulanan(df_prod: pd.DataFrame, produk_key: int, akhir: pd.Period) -> pd.Series:
    s = df_prod[df_prod["produk_key"] == produk_key].groupby("bulan_periode")["jumlah"].sum()
    if s.empty:
        return s
    idx = pd.period_range(s.index.min(), akhir, freq="M")
    return s.reindex(idx, fill_value=0).astype(float)


def hitung_semua(df: pd.DataFrame, parameter: pd.DataFrame | None = None) -> dict:
    """Perhitungan murni (tanpa basis data) agar dapat diuji."""
    valid = df[df["is_penjualan_valid"]]
    per = periode_analisis(valid)
    prod = data_produk(valid)
    prod = prod[prod["bulan_periode"] <= per["akhir"]]
    abc = pareto_abc(prod[prod["bulan_periode"] >= per["awal_pareto"]])
    kelas_a = abc[abc["kelas"] == "A"]
    param = parameter.set_index("produk_key") if parameter is not None and len(parameter) else pd.DataFrame()
    hari = per["bulan_ramalan"].days_in_month
    ramal, evals, reks, belum = [], [], [], []
    for _, r in kelas_a.iterrows():
        s = deret_bulanan(prod, r["produk_key"], per["akhir"])
        if len(s) < config.MIN_RIWAYAT:
            belum.append(dict(produk_key=r["produk_key"], sku=r["sku"], nama_produk=r["nama_produk"],
                              riwayat_bulan=len(s)))
            continue
        h = evaluasi_sku(s.values, config.BULAN_UJI)
        bulan = [p.to_timestamp().date() for p in s.index]
        for metode, f, prm in (("MA", h["f_ma"], h["n"]), ("SES", h["f_ses"], h["alpha"])):
            for i, b in enumerate(bulan):
                if np.isnan(f[i]):
                    continue
                ramal.append(dict(produk_key=r["produk_key"], bulan=b, metode=metode, parameter=prm,
                                  jenis_data="latih" if i < h["n_latih"] else "uji", aktual=s.values[i],
                                  ramalan=float(f[i])))
            ramal.append(dict(produk_key=r["produk_key"], bulan=per["bulan_ramalan"].to_timestamp().date(),
                              metode=metode, parameter=prm, jenis_data="ramalan", aktual=None,
                              ramalan=float(f[len(s)])))
            mape_key = "mape_uji_ma" if metode == "MA" else "mape_uji_ses"
            evals.append(dict(produk_key=r["produk_key"], metode=metode, parameter=prm,
                              mae_latih=h["mae_latih_ma" if metode == "MA" else "mae_latih_ses"],
                              mae_uji=h["mae_uji_ma" if metode == "MA" else "mae_uji_ses"],
                              mape_uji=h[mape_key], bulan_nol_uji=h["bulan_nol_uji"], terpilih=h["metode"] == metode))
        p = param.loc[r["produk_key"]] if r["produk_key"] in param.index else None
        lt = int(p["lead_time_hari"]) if p is not None and pd.notna(p["lead_time_hari"]) else config.LEAD_TIME_DEFAULT
        sl = float(p["tingkat_layanan"]) if p is not None and pd.notna(p["tingkat_layanan"]) else config.TINGKAT_LAYANAN_DEFAULT
        tinjau = int(p["periode_tinjau_hari"]) if p is not None and pd.notna(p["periode_tinjau_hari"]) else config.PERIODE_TINJAU
        stok = int(p["stok_saat_ini"]) if p is not None and pd.notna(p["stok_saat_ini"]) else None
        inv = hitung_persediaan(h["ramalan_berikut"], hari, h["sigma_galat"], lt, sl, tinjau, stok)
        reks.append(dict(produk_key=r["produk_key"], bulan_ramalan=per["bulan_ramalan"].to_timestamp().date(),
                         ramalan_bulanan=h["ramalan_berikut"], d_harian=inv["d_harian"], sigma_galat=h["sigma_galat"],
                         lead_time_hari=lt, tingkat_layanan=sl, nilai_z=inv["nilai_z"],
                         safety_stock=inv["safety_stock"], reorder_point=inv["reorder_point"],
                         stok_target=inv["stok_target"], stok_saat_ini=stok, jumlah_pesan=inv["jumlah_pesan"],
                         status=inv["status"]))
    return dict(periode=per, abc=abc, ramalan=pd.DataFrame(ramal), evaluasi=pd.DataFrame(evals),
                rekomendasi=pd.DataFrame(reks), data_belum_cukup=pd.DataFrame(belum))


def jalankan_analisis(engine) -> dict:
    df = load_penjualan(engine)
    if df.empty or not df["is_penjualan_valid"].any():
        return {"pesan": "Belum ada data penjualan."}
    parameter = query(engine, "SELECT * FROM parameter_persediaan")
    h = hitung_semua(df, parameter)
    per = h["periode"]
    abc = h["abc"].assign(periode_awal=per["awal_pareto"].to_timestamp().date(),
                          periode_akhir=per["akhir"].to_timestamp(how="end").date())
    with engine.begin() as c:
        for t in ("hasil_abc", "hasil_peramalan", "evaluasi_peramalan", "rekomendasi_persediaan"):
            c.execute(text(f"DELETE FROM {t}"))
        cols = ["produk_key", "periode_awal", "periode_akhir", "gmv", "unit", "persen_kontribusi",
                "persen_kumulatif", "kelas"]
        abc[cols].to_sql("hasil_abc", c, schema="dm_penjualan", if_exists="append", index=False)
        for nama, tabel in (("ramalan", "hasil_peramalan"), ("evaluasi", "evaluasi_peramalan"),
                            ("rekomendasi", "rekomendasi_persediaan")):
            if len(h[nama]):
                h[nama].to_sql(tabel, c, schema="dm_penjualan", if_exists="append", index=False)
    return {"pesan": "OK", "kelas_a": int((abc["kelas"] == "A").sum()), "diramal": len(h["rekomendasi"]),
            "periode": per}
