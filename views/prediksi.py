import html

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import config
from analysis.inventory import hitung_persediaan
from components.ui import (NAVY, ORANYE, TINGGI, WARNA, angka, bulan_tahun, data_query, gaya, kartu, potong_nama,
                           tabel)

# ---------------------------------------------------------------- istilah layar (bahasa awam)
STATUS = {"Pesan": "🔴 Perlu pesan sekarang", "Aman": "🟢 Stok masih aman",
          "Parameter belum lengkap": "⚪ Isi stok dulu"}
URUTAN_STATUS = {"Pesan": 0, "Parameter belum lengkap": 1, "Aman": 2}
NAMA_METODE = {"MA": "rata-rata bergerak", "SES": "pemulusan eksponensial"}
BANTU = {
    "batas": "Batas pesan ulang (ROP): jika stok sama atau di bawah angka ini, segera pesan.",
    "cadangan": "Stok pengaman (safety stock): cadangan jika penjualan lebih ramai dari perkiraan.",
    "ideal": "Stok target: jumlah stok setelah barang pesanan datang.",
    "saran": "Jumlah pesan = stok target − stok sekarang.",
    "isi_stok": "Stok sekarang belum diisi di menu Manajemen data → Parameter persediaan.",
    "belum": f"Produk ini baru dijual kurang dari {config.MIN_RIWAYAT} bulan, jadi belum bisa diperkirakan.",
    "meleset": "Rata-rata selisih perkiraan dengan penjualan sebenarnya.",
}
KAMUS = [
    ("MA (*Moving Average*)", "menebak dari rata-rata penjualan n bulan terakhir."),
    ("SES (*Single Exponential Smoothing*)", "menebak dengan bobot lebih besar pada bulan terbaru; α = 0,1–0,9."),
    ("MAE", "rata-rata meleset dalam unit per bulan; makin kecil makin tepat."),
    ("MAPE", "rata-rata meleset dalam persen (kriteria Lewis): < 10% sangat akurat, 10–20% baik, 20–50% layak, "
             "> 50% tidak akurat."),
    ("σ galat", "besar naik-turunnya selisih ramalan, dipakai untuk menghitung stok pengaman."),
    ("Safety stock (SS)", "stok pengaman. **ROP** = batas pesan ulang. **Stok target (ST)** = stok setelah pesan. "
                          "**Q** = jumlah pesan."),
    ("Lead time (L)", "lama barang datang (hari). **T** = periode tinjau (hari). **Z** = nilai tingkat layanan."),
]


def ketepatan(mape) -> str:
    """Label tingkat ketepatan dari MAPE (kriteria Lewis)."""
    if mape is None or pd.isna(mape):
        return "Tidak dapat dihitung"
    if mape < 10:
        return "Sangat akurat"
    if mape <= 20:
        return "Baik"
    if mape <= 50:
        return "Layak"
    return "Tidak akurat"


_CSS_HAL = """<style>
.lbl{font-size:.7rem;font-weight:800;letter-spacing:.12em;text-transform:uppercase;margin-bottom:.3rem}
/* kotak jawaban utama */
.jwb{font-family:inherit;padding:1.1rem 1.3rem;margin:.3rem 0 1.1rem}
.jwb .besar{font-size:2rem;font-weight:800;line-height:1.15}
.jwb .kecil{font-size:.9rem;line-height:1.5;margin-top:.35rem}
.jwb.pesan{background:#F06A2A;color:#FFFFFF}.jwb.pesan .lbl{color:#18213A}
.jwb.aman{background:#18213A;color:#FFFFFF}.jwb.aman .lbl{color:#F08C2E}.jwb.aman .kecil{color:#C9D2EA}
.jwb.isi{background:#EEF1F8;color:#18213A;border-left:5px solid #F06A2A}.jwb.isi .lbl{color:#F06A2A}
/* empat angka */
.empat{font-family:inherit;color:#18213A;display:grid;grid-template-columns:repeat(4,1fr);gap:1.4rem;margin-bottom:1rem}
.empat>div{border-top:3px solid #18213A;padding-top:.6rem}
.empat .nil{font-size:2.4rem;font-weight:800;line-height:1;color:#F06A2A;margin:.25rem 0 .4rem}
.empat .ket{font-size:.8rem;color:#4A5572}
/* baris ketepatan */
.tepat{font-family:inherit;color:#18213A;background:#EEF1F8;padding:.75rem 1rem;font-size:.88rem;line-height:1.55;
  display:flex;gap:1rem;margin-bottom:.6rem}
.tepat .lbl{color:#F06A2A;flex:none;margin:0;padding-top:.15rem}
/* kartu rincian (untuk laporan) */
.rc{font-family:inherit;color:#18213A;margin-top:.25rem}
.rc .kepala{color:#4A5572;font-size:.88rem;line-height:1.5;margin:0 0 .9rem}
.rc .mae{display:grid;grid-template-columns:repeat(3,1fr);border:1.5px solid #18213A;margin-bottom:1.4rem}
.rc .mae>div{padding:1rem 1.2rem}
.rc .mae .nil{font-size:2rem;font-weight:800;line-height:1.1}
.rc .mae .ket{font-size:.8rem;color:#4A5572;margin-top:.25rem}
.rc .mae .pilih{background:#EEF1F8}
.rc .mae .pilih .lbl,.rc .mae .pilih .nil{color:#F06A2A}
.rc .mae .ramal{background:#18213A;color:#FFFFFF}
.rc .mae .ramal .lbl{color:#F08C2E}.rc .mae .ramal .ket{color:#C9D2EA}
.rc .angka{display:grid;grid-template-columns:repeat(4,1fr);gap:1.4rem;margin-bottom:1.2rem}
.rc .angka>div{border-top:3px solid #18213A;padding-top:.6rem}
.rc .angka .nil{font-size:2.2rem;font-weight:800;line-height:1;color:#F06A2A;margin:.2rem 0 .4rem}
.rc .angka .gelap .nil{color:#18213A}
.rc .angka .ket{font-size:.8rem;color:#4A5572}
.rc .langkah{display:grid;grid-template-columns:repeat(2,1fr);column-gap:2rem}
.rc .langkah>div{display:flex;gap:1rem;border-top:1px solid #C9D0DE;padding:.8rem 0 1rem}
.rc .langkah .no{font-size:1.3rem;font-weight:800;color:#F06A2A;min-width:1.8rem}
.rc .langkah b{display:block;font-size:.88rem;margin-bottom:.15rem}
.rc .langkah span{font-size:.84rem;color:#2B3552;line-height:1.5}
@media (max-width:900px){.empat,.rc .mae,.rc .angka,.rc .langkah{grid-template-columns:1fr 1fr}
  .rc .mae .ramal{grid-column:span 2}}
</style>"""


def jawaban_html(h) -> str:
    """Kotak jawaban utama untuk SKU terpilih, sesuai status rekomendasi."""
    rop, st_ = angka(h["reorder_point"]), angka(h["stok_target"])
    if h["status"] == "Pesan":
        kelas, besar = "pesan", f"Pesan sekarang: {angka(h['jumlah_pesan'])} unit"
        kecil = (f"Stok sekarang {angka(h['stok_param'])} unit sudah mencapai batas pesan ulang ({rop} unit). "
                 f"Setelah barang datang, stok menjadi sekitar {st_} unit.")
    elif h["status"] == "Aman":
        kelas, besar = "aman", "Stok masih aman, belum perlu pesan"
        kecil = (f"Stok sekarang {angka(h['stok_param'])} unit masih di atas batas pesan ulang. Pesan lagi saat stok "
                 f"tinggal {rop} unit.")
    else:
        kelas, besar = "isi", "Isi stok saat ini dulu di Manajemen Data"
        kecil = ("Buka Manajemen data → Parameter persediaan dan isi stok sekarang produk ini agar sarannya bisa "
                 "dihitung.")
    return (f'<div class="jwb {kelas}"><div class="lbl">Rekomendasi</div><div class="besar">{besar}</div>'
            f'<div class="kecil">{kecil}</div></div>')


def empat_angka_html(h, bulan: str) -> str:
    isi = [("Perkiraan terjual bulan depan", angka(h["ramalan_bulanan"], 1), f"unit di {bulan}"),
           ("Pesan saat stok tinggal", angka(h["reorder_point"]), "unit · ROP"),
           ("Stok setelah pesan", angka(h["stok_target"]), "unit · stok target"),
           ("Stok pengaman", angka(h["safety_stock"]), "unit · safety stock (SS)")]
    return '<div class="empat">' + "".join(
        f'<div><div class="lbl">{j}</div><div class="nil">{n}</div><div class="ket">{k}</div></div>'
        for j, n, k in isi) + "</div>"


def ketepatan_html(e, m_pilih) -> str:
    lain = "MA" if m_pilih == "SES" else "SES"
    mae_p, mae_l, mp = e.loc[m_pilih, "mae_uji"], e.loc[lain, "mae_uji"], e.loc[m_pilih, "mape_uji"]
    banding = "sama tepat dengan" if mae_p == mae_l else "lebih tepat dari"
    teks_mape = "MAPE tidak dapat dihitung" if pd.isna(mp) else f"MAPE {angka(mp, 2)}% ({ketepatan(mp).lower()})"
    return (f'<div class="tepat"><div class="lbl">Ketepatan</div><div>Metode dipakai: <b>{m_pilih}</b> ({banding} '
            f'{lain}). Rata-rata meleset <b>±{angka(mae_p, 1)} unit/bulan</b> — MAE {m_pilih} {angka(mae_p, 3)} vs '
            f'{lain} {angka(mae_l, 3)}; {teks_mape}.</div></div>')


def rincian_html(h, e, m_pilih) -> str:
    """Kartu rincian satu SKU untuk laporan: hasil uji kedua metode, hasil persediaan, dan langkah rumus.
    Hanya menyusun tampilan dari angka yang sudah dihitung."""
    esc = html.escape
    L = int(h["lead_time"])
    T = int(h["periode_tinjau_hari"]) if pd.notna(h["periode_tinjau_hari"]) else config.PERIODE_TINJAU
    hari = pd.Timestamp(h["bulan_ramalan"]).days_in_month
    stok = None if pd.isna(h["stok_param"]) else int(h["stok_param"])
    ss, rop, st_, q = (angka(h[k]) for k in ("safety_stock", "reorder_point", "stok_target", "jumlah_pesan"))
    d3, ssr = angka(h["d_harian"], 3), angka(h["ss_raw"], 2)

    def mae(m, param):
        mp = e.loc[m, "mape_uji"]
        ket = "MAPE tidak dapat dihitung" if pd.isna(mp) else f"MAPE {angka(mp, 2)}% — {ketepatan(mp).lower()}"
        return (f'<div class="{"pilih" if m == m_pilih else ""}"><div class="lbl">MAE uji {m} ({param})'
                f'{" ✔" if m == m_pilih else ""}</div><div class="nil">{angka(e.loc[m, "mae_uji"], 3)}</div>'
                f'<div class="ket">{ket}</div></div>')

    if h["status"] == "Pesan":
        ket_q = f"Q = {st_} − {angka(stok)}"
    elif h["status"] == "Aman":
        ket_q = f"stok {angka(stok)} > ROP, belum perlu pesan"
    else:
        q, ket_q = "–", "stok saat ini belum diisi"

    return f"""<div class="rc">
<p class="kepala">SKU {esc(str(h["sku"]))} — {esc(str(h["nama_produk"]))}. Tingkat layanan {angka(h["sl_pakai"] * 100)}%{" (bawaan)" if h["sl_asumsi"] else ""}
(Z = {angka(h["nilai_z"], 2)}), lead time {L} hari{" (asumsi)" if h["lt_asumsi"] else ""}, periode tinjau {T} hari.</p>
<div class="mae">{mae("MA", f"n = {angka(e.loc['MA', 'parameter'])}")}{mae("SES", f"α = {angka(e.loc['SES', 'parameter'], 1)}")}
<div class="ramal"><div class="lbl">Ramalan {bulan_tahun(h["bulan_ramalan"])}</div>
<div class="nil">{angka(h["ramalan_bulanan"], 3)}</div>
<div class="ket">unit, metode {m_pilih} · σ<sub>e</sub> = {angka(h["sigma_galat"], 3)}</div></div></div>
<div class="angka">
<div><div class="lbl">Safety stock</div><div class="nil">{ss}</div><div class="ket">unit</div></div>
<div><div class="lbl">ROP</div><div class="nil">{rop}</div><div class="ket">unit</div></div>
<div><div class="lbl">Stok target</div><div class="nil">{st_}</div><div class="ket">unit</div></div>
<div class="gelap"><div class="lbl">Jumlah pesan</div><div class="nil">{q}</div><div class="ket">{ket_q}</div></div>
</div>
<div class="langkah">
<div><div class="no">01</div><div><b>Permintaan harian</b>
<span>d = {angka(h["ramalan_bulanan"], 3)} ÷ {hari} = {d3} unit/hari.</span></div></div>
<div><div class="no">02</div><div><b>Safety stock</b>
<span>σ<sub>L</sub> = {angka(h["sigma_galat"], 3)} × √({L}/30) = {angka(h["sigma_l"], 3)};
SS = {angka(h["nilai_z"], 2)} × {angka(h["sigma_l"], 3)} = {ssr} → {ss} unit.</span></div></div>
<div><div class="no">03</div><div><b>Reorder point</b>
<span>ROP = {d3} × {L} + {ssr} = {angka(h["rop_raw"], 2)} → {rop} unit.</span></div></div>
<div><div class="no">04</div><div><b>Stok target</b>
<span>ST = {d3} × ({T} + {L}) + {ssr} = {angka(h["st_raw"], 2)} → {st_} unit.</span></div></div>
</div>
</div>"""


# ================================================================ halaman
st.html(_CSS_HAL)
st.title("Prediksi & rekomendasi stok")

ev = data_query("""SELECT e.*, d.sku, d.nama_produk, d.is_eksklusif FROM evaluasi_peramalan e
                   JOIN dim_produk d USING (produk_key)""")
ram = data_query("SELECT * FROM hasil_peramalan ORDER BY bulan")
rek = data_query("""SELECT r.*, d.sku, d.nama_produk, d.is_eksklusif, p.lead_time_hari AS lt_param,
                    p.stok_saat_ini AS stok_param, p.periode_tinjau_hari, p.tingkat_layanan AS sl_param
                    FROM rekomendasi_persediaan r JOIN dim_produk d USING (produk_key)
                    LEFT JOIN parameter_persediaan p USING (produk_key)""")
abc = data_query("""SELECT h.produk_key, h.periode_awal, h.periode_akhir, d.sku, d.nama_produk FROM hasil_abc h
                    JOIN dim_produk d USING (produk_key) WHERE h.kelas = 'A'""")
if abc.empty:
    st.info("Hasil analisis belum tersedia. Jalankan ETL di halaman Manajemen data.", icon=":material/hourglass_empty:")
    st.stop()

uji = ram[ram["jenis_data"] == "uji"]["bulan"]
bulan_ramal = ram[ram["jenis_data"] == "ramalan"]["bulan"].max() if len(ram) else None
akhir_data = abc["periode_akhir"].iloc[0]
bulan_depan = bulan_tahun(bulan_ramal) if bulan_ramal is not None else "bulan depan"
periode_uji = f"{bulan_tahun(uji.min())} – {bulan_tahun(uji.max())}" if len(uji) else "masa uji"
st.caption(f"Perkiraan penjualan {bulan_depan} dan saran kapan serta berapa banyak memesan, untuk produk prioritas "
           "(kelas A).")

# wadah ditempatkan sesuai urutan halaman; pengaturan dibuat di bawah lalu hasilnya diisi ke sini
slot_kpi = st.container()
slot_produk = st.container()
slot_tabel = st.container()
slot_belum = st.container()

with kartu("pengaturan"):
    st.subheader("Pengaturan perhitungan", anchor=False)
    k1, k2 = st.columns(2)
    sl = k1.segmented_control(
        "Tingkat layanan bawaan (untuk produk yang belum diisi)", [0.90, 0.95, 0.99], default=0.95,
        format_func={0.90: "Hemat (90%)", 0.95: "Seimbang (95%) — disarankan", 0.99: "Sangat aman (99%)"}.get,
        help="Lebih aman = stok pengaman lebih besar: risiko kehabisan lebih kecil, tetapi modal tertahan lebih "
             "banyak. Tingkat layanan yang sudah diisi per produk di Parameter persediaan tetap diutamakan.")
    sl = sl if sl is not None else config.TINGKAT_LAYANAN_DEFAULT
    lt_def = k2.selectbox("Lama barang datang bawaan (untuk produk yang belum diisi)", [14, 30, 45], index=1,
                          format_func=lambda x: f"{x} hari",
                          help="Dipakai jika lama barang datang suatu produk belum diisi di Parameter persediaan.")
    st.caption("Nilai bawaan ini hanya dipakai untuk produk yang belum diisi di Manajemen data → Parameter "
               "persediaan; angka di atas langsung dihitung ulang saat pilihan diubah.")

# hitung ulang rekomendasi sesuai pilihan (parameter SKU tetap diutamakan untuk lead time dan stok)
hasil = []
for _, r in rek.iterrows():
    lt = int(r["lt_param"]) if pd.notna(r["lt_param"]) else lt_def
    stok = int(r["stok_param"]) if pd.notna(r["stok_param"]) else None
    tinjau = int(r["periode_tinjau_hari"]) if pd.notna(r["periode_tinjau_hari"]) else config.PERIODE_TINJAU
    sl_r = float(r["sl_param"]) if pd.notna(r["sl_param"]) else sl   # nilai per SKU diutamakan
    hari = pd.Timestamp(r["bulan_ramalan"]).days_in_month
    inv = hitung_persediaan(float(r["ramalan_bulanan"]), hari, float(r["sigma_galat"]), lt, sl_r, tinjau, stok)
    hasil.append({**r.to_dict(), **inv, "lead_time": lt, "lt_asumsi": pd.isna(r["lt_param"]), "sl_pakai": sl_r,
                  "sl_asumsi": pd.isna(r["sl_param"])})
hasil = pd.DataFrame(hasil)

terpilih = ev[ev["terpilih"]].set_index("produk_key") if len(ev) else pd.DataFrame()
if len(hasil):
    hasil["mape"] = hasil["produk_key"].map(terpilih["mape_uji"]) if len(terpilih) else None
    hasil["ketepatan"] = hasil["mape"].map(ketepatan)
    # paling mendesak dulu: status Pesan (stok paling jauh di bawah ROP), lalu Isi stok dulu, lalu Aman
    hasil["_u"] = hasil["status"].map(URUTAN_STATUS)
    hasil["_selisih"] = (hasil["stok_param"] - hasil["reorder_point"]).astype(float)
    hasil = hasil.sort_values(["_u", "_selisih", "sku"], na_position="last").reset_index(drop=True)

aktual = ram[(ram["metode"] == "SES") & ram["aktual"].notna()]
catatan = {}
for pk, g in aktual.groupby("produk_key"):
    nol = 0
    for x in g.sort_values("bulan")["aktual"].values[::-1]:
        if x > 0:
            break
        nol += 1
    if nol >= config.BULAN_NOL_PERINGATAN:
        catatan[pk] = f"Tidak ada penjualan {nol} bulan terakhir: cek apakah stok habis atau produk tidak aktif."
belum = abc[~abc["produk_key"].isin(ev["produk_key"])]


def jumlah(status):
    return int((hasil["status"] == status).sum()) if len(hasil) else 0


# ---------------------------------------------------------------- 1. angka ringkas
with slot_kpi:
    kartu_kpi = [
        ("Perlu pesan sekarang", jumlah("Pesan"), "Produk yang stoknya sudah sama atau di bawah batas pesan ulang."),
        ("Stok masih aman", jumlah("Aman"), "Produk yang stoknya masih di atas batas pesan ulang."),
        ("Isi stok dulu", jumlah("Parameter belum lengkap"), BANTU["isi_stok"]),
        ("Belum bisa diperkirakan", len(belum), BANTU["belum"]),
    ]
    for i, (kol, (label_kpi, nilai, bantuan)) in enumerate(zip(st.columns(4), kartu_kpi)):
        with kol, kartu(f"kpi_{i}", height="stretch"):
            st.metric(label_kpi, nilai, help=bantuan)

# ---------------------------------------------------------------- 2. rekomendasi untuk produk terpilih
pk, e, m_pilih, hr = None, None, None, None
if len(ev):
    with slot_produk, kartu("rekomendasi_produk"):
        st.subheader("Rekomendasi per produk", anchor=False)
        pilihan = ev[ev["terpilih"]].sort_values("sku")
        label = {r.produk_key: f"{r.nama_produk} (SKU {r.sku})" for r in pilihan.itertuples()}
        pk = st.selectbox("Pilih produk", list(label), format_func=label.get)
        e = ev[ev["produk_key"] == pk].set_index("metode")
        m_pilih = e.index[e["terpilih"]][0]
        hr = hasil[hasil["produk_key"] == pk] if len(hasil) else hasil

        if not len(hr):
            st.info("Data belum cukup untuk memberi rekomendasi produk ini.", icon=":material/hourglass_empty:")
        else:
            h = hr.iloc[0]
            st.html(jawaban_html(h) + empat_angka_html(h, bulan_depan) + ketepatan_html(e, m_pilih))
            st.html(rincian_html(h, e, m_pilih))
            if h["lt_asumsi"]:
                st.caption(f":material/info: Lama barang datang memakai asumsi {h['lead_time']} hari; ubah di "
                           "Manajemen data → Parameter persediaan jika berbeda.")
            if pk in catatan:
                st.caption(f":material/warning: {catatan[pk]}")

        r = ram[ram["produk_key"] == pk]
        a = r[(r["metode"] == "SES") & r["aktual"].notna()]
        fig = go.Figure()
        ut = r[r["jenis_data"] == "uji"]["bulan"]
        if len(ut):
            fig.add_vrect(x0=pd.Timestamp(ut.min()) - pd.Timedelta(days=15),
                          x1=pd.Timestamp(ut.max()) + pd.Timedelta(days=15), fillcolor="#E6EAF2", opacity=0.7,
                          line_width=0, layer="below", annotation_text="Masa uji",
                          annotation_position="top left", annotation_font=dict(color="#4A5572", size=11))
        fig.add_scatter(x=a["bulan"], y=a["aktual"], name="Aktual", mode="lines+markers",
                        line=dict(color=NAVY, width=2.5), marker=dict(size=6),
                        hovertemplate="%{x|%b %Y}<br>Terjual %{y:,.0f} unit<extra></extra>")
        for m in ("MA", "SES"):
            s = r[r["metode"] == m]
            dipilih = m == m_pilih
            fig.add_scatter(x=s["bulan"], y=s["ramalan"], mode="lines",
                            name=f"Ramalan {m}" + (" (dipakai)" if dipilih else ""),
                            line=dict(color=ORANYE if dipilih else WARNA["netral"], width=3 if dipilih else 1.5,
                                      dash="solid" if dipilih else "dot"),
                            hovertemplate=f"%{{x|%b %Y}}<br>Ramalan {m} %{{y:,.1f}} unit<extra></extra>")
        depan = r[(r["metode"] == m_pilih) & (r["jenis_data"] == "ramalan")]
        if len(depan):
            fig.add_scatter(x=depan["bulan"], y=depan["ramalan"], mode="markers+text", showlegend=False,
                            marker=dict(size=12, color=ORANYE, line=dict(color="#FFFFFF", width=2)),
                            text=[f"{angka(x, 1)}" for x in depan["ramalan"]], textposition="top center",
                            textfont=dict(color=ORANYE, size=12, weight=800),
                            hovertemplate="%{x|%b %Y}<br>Ramalan %{y:,.1f} unit<extra></extra>")
        gaya(fig, TINGGI, "Penjualan aktual vs ramalan")
        fig.update_yaxes(title_text="Unit terjual")
        st.plotly_chart(fig, width="stretch")
        st.caption(f"Garis navy = penjualan sebenarnya, garis oranye = ramalan yang dipakai; titik oranye = ramalan "
                   f"{bulan_depan}.")

# ---------------------------------------------------------------- 3. tabel semua SKU kelas A
with slot_tabel, kartu("rekomendasi"):
    st.subheader(f"Semua produk kelas A — {bulan_depan}", anchor=False)
    if len(hasil):
        st.caption("Diurutkan dari yang paling perlu dipesan.")
        t = potong_nama(hasil.assign(Status=hasil["status"].map(STATUS)), "nama_produk")[
            ["nama_produk", "sku", "Status", "stok_param", "reorder_point", "stok_target", "jumlah_pesan",
             "safety_stock"]].rename(columns={
                 "nama_produk": "Produk", "sku": "SKU", "stok_param": "Stok sekarang",
                 "reorder_point": "Batas pesan ulang", "stok_target": "Stok ideal setelah pesan",
                 "jumlah_pesan": "Saran jumlah pesan", "safety_stock": "Stok cadangan"})
        kol = st.column_config
        st.dataframe(t, hide_index=True, width="stretch", column_config={
            "Stok sekarang": kol.NumberColumn(help="Kosong berarti belum diisi di Manajemen data."),
            "Batas pesan ulang": kol.NumberColumn("Pesan saat stok ≤ (ROP)", help=BANTU["batas"]),
            "Stok ideal setelah pesan": kol.NumberColumn("Stok target", help=BANTU["ideal"]),
            "Saran jumlah pesan": kol.NumberColumn("Jumlah pesan", help=BANTU["saran"]),
            "Stok cadangan": kol.NumberColumn("Stok pengaman (SS)", help=BANTU["cadangan"]),
        })
        unduh = hasil.assign(Status=hasil["status"].map(STATUS))[
            ["nama_produk", "sku", "Status", "stok_param", "reorder_point", "stok_target", "jumlah_pesan",
             "safety_stock", "ramalan_bulanan", "lead_time", "ketepatan"]].rename(columns={
                 "nama_produk": "Produk", "sku": "SKU", "stok_param": "Stok sekarang", "reorder_point": "ROP",
                 "stok_target": "Stok target", "jumlah_pesan": "Jumlah pesan", "safety_stock": "Safety stock",
                 "ramalan_bulanan": "Ramalan bulan depan", "lead_time": "Lead time (hari)",
                 "ketepatan": "Tingkat ketepatan"})
        st.download_button("Unduh CSV", unduh.to_csv(index=False).encode("utf-8-sig"), "rekomendasi_stok.csv",
                           "text/csv", icon=":material/download:")
    else:
        st.info("Belum ada produk yang bisa diperkirakan.")

# ---------------------------------------------------------------- 4. data belum cukup
if len(belum):
    with slot_belum, kartu("belum_cukup"):
        st.subheader("Data belum cukup", anchor=False)
        st.caption(f"Produk ini baru dijual kurang dari {config.MIN_RIWAYAT} bulan; perkiraan muncul otomatis setelah "
                   "datanya cukup. Sementara itu, pantau stoknya secara manual.")
        tabel(belum.sort_values("sku")[["nama_produk", "sku"]].rename(columns={"nama_produk": "Produk", "sku": "SKU"})
              .assign(Keterangan="Data belum cukup"), alt="Produk kelas A yang belum bisa diperkirakan")

# ---------------------------------------------------------------- 5. cara hitung (untuk laporan)
with st.expander("Cara hitung (untuk laporan)", icon=":material/functions:"):
    if pk is not None:
        d = e.reset_index()[["metode", "parameter", "mae_latih", "mae_uji", "mape_uji", "bulan_nol_uji",
                             "terpilih"]].copy()
        d.insert(1, "Nama metode", d["metode"].map(lambda x: NAMA_METODE[x].capitalize()))
        d["Tingkat ketepatan"] = d["mape_uji"].map(ketepatan)
        d["mape_uji"] = d["mape_uji"].map(lambda x: "tidak dapat dihitung" if pd.isna(x) else angka(x, 2) + "%")
        d["terpilih"] = d["terpilih"].map({True: "✔", False: ""})
        st.markdown(f"**Detail evaluasi produk terpilih** — periode uji {periode_uji}.")
        st.dataframe(d.rename(columns={"metode": "Metode", "parameter": "Parameter (n / α)",
                                       "mae_latih": "MAE latih", "mae_uji": "MAE uji", "mape_uji": "MAPE uji",
                                       "bulan_nol_uji": "Bulan nol dikecualikan", "terpilih": "Terpilih"}),
                     hide_index=True, width="stretch",
                     column_config={"Parameter (n / α)": st.column_config.NumberColumn(format="%.1f"),
                                    "MAE latih": st.column_config.NumberColumn(format="%.3f"),
                                    "MAE uji": st.column_config.NumberColumn(
                                        format="%.3f", help=BANTU["meleset"] + " (unit, periode uji)")})
    st.markdown("**Metode**")
    st.markdown(
        f"- Data penjualan sampai **{bulan_tahun(akhir_data)}**; objek: SKU kelas A dengan riwayat ≥ "
        f"{config.MIN_RIWAYAT} bulan.\n"
        + (f"- Periode uji: **{periode_uji}** ({config.BULAN_UJI} bulan terakhir).\n" if len(uji) else "")
        + "- MA dengan n ∈ {2, …, 6} dan SES dengan α ∈ {0,1; …; 0,9}. Parameter dipilih dengan MAE latih "
          "terkecil; metode dipilih dengan MAE uji terkecil.\n"
          "- MAPE hanya dihitung pada bulan dengan penjualan > 0 (kriteria Lewis).\n"
          "- Persediaan (dibulatkan ke atas):")
    st.latex(r"SS = Z \times \sigma_{galat} \times \sqrt{L/30}")
    st.latex(r"ROP = d \times L + SS \qquad ST = d \times (T + L) + SS \qquad Q = ST - \text{stok}")
    st.markdown("**Istilah**\n\n" + "\n".join(f"- **{j}**: {k}" for j, k in KAMUS))
