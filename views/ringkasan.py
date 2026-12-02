import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from analysis.kpi import hitung_kpi, kpi_bulanan, pertumbuhan
from analysis.pareto import data_produk
from components.ui import (TINGGI, WARNA, angka, butuh_data, data_query, filter_sidebar, gaya, kartu, pendek, persen,
                           pita, rp_ringkas, rupiah, sumbu_rupiah, tabel, valid)

st.title("Ringkasan")
df = butuh_data()
cur, prev, (a, b) = filter_sidebar(df)
st.caption(f"Periode {a:%d/%m/%Y} – {b:%d/%m/%Y}, dibandingkan dengan periode sebelumnya yang sama panjang.")
v, vp = valid(cur), valid(prev)
k, kp = hitung_kpi(v), hitung_kpi(vp)
g = pertumbuhan(k["gmv"], kp["gmv"])
m = kpi_bulanan(v) if not v.empty else None


def delta(x, y):
    p = pertumbuhan(x, y)
    return None if p is None else persen(p)


def tren(kolom):
    """Deret bulanan untuk sparkline di kartu KPI."""
    if m is None or len(m) < 2:
        return None
    s = m["gmv"].pct_change().mul(100).dropna() if kolom == "tumbuh" else m[kolom]
    return s.round(2).tolist()


kpi = [
    ("Nilai penjualan (GMV)", rupiah(k["gmv"], True), delta(k["gmv"], kp["gmv"]),
     f"Total nilai barang terjual sebelum ongkir dan potongan marketplace. Nilai lengkap: {rupiah(k['gmv'])}", "gmv"),
    ("Unit terjual", angka(k["unit"]), delta(k["unit"], kp["unit"]),
     "Jumlah barang (unit) yang terjual dari pesanan yang tidak dibatalkan.", "unit"),
    ("Jumlah pesanan", angka(k["pesanan"]), delta(k["pesanan"], kp["pesanan"]),
     "Banyaknya pesanan yang tidak dibatalkan. Satu pesanan bisa berisi beberapa barang.", "pesanan"),
    ("Rata-rata belanja (AOV)", rupiah(k["aov"]), delta(k["aov"], kp["aov"]),
     "Rata-rata belanja per pesanan: nilai penjualan dibagi jumlah pesanan.", "aov"),
    ("Pertumbuhan penjualan", persen(g) if g is not None else "–", None,
     "Perubahan nilai penjualan (GMV) dibanding periode sebelumnya yang sama panjang. Kosong jika periode "
     "sebelumnya tidak ada penjualan.", "tumbuh"),
]
for kol, (label, nilai, d, bantuan, seri) in zip(st.columns(5), kpi):
    with kol, kartu(f"kpi_{seri}", height="stretch"):
        st.metric(label, nilai, d, help=bantuan, chart_data=tren(seri), chart_type="area")

if v.empty:
    st.info("Tidak ada penjualan pada filter ini.", icon=":material/filter_alt_off:")
    st.stop()

# satu kalimat kesimpulan (semua angka dari data yang sedang difilter)
produk_v = data_produk(v)
if g is None:
    banding = "belum bisa dibandingkan dengan periode sebelumnya"
elif g == 0:
    banding = "**sama** dengan periode sebelumnya"
else:
    banding = f"**{'naik' if g > 0 else 'turun'} {persen(abs(g))}** dari periode sebelumnya"
kalimat = (f"Terjual **{angka(k['unit'])} unit** senilai **{rp_ringkas(k['gmv'])}** dari "
           f"**{angka(k['pesanan'])} pesanan**, {banding}")
if not produk_v.empty:
    kalimat += f"; produk terlaris **{pendek(produk_v.groupby('nama_produk')['subtotal'].sum().idxmax(), 40)}**"
pita(kalimat + ".")

kiri, kanan = st.columns([2, 1])
with kiri, kartu("gmv_bulanan", height="stretch"):
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_bar(x=m["bulan"], y=m["gmv"], name="GMV", marker_color=WARNA["utama"],
                customdata=m["gmv"].map(rp_ringkas), hovertemplate="%{x}<br>GMV %{customdata}<extra></extra>")
    fig.add_scatter(x=m["bulan"], y=m["unit"], name="Unit", mode="lines+markers",
                    line=dict(color=WARNA["kedua"], width=2.5, dash="dot", shape="spline"),
                    marker=dict(size=6, color="#FFFFFF", line=dict(color=WARNA["kedua"], width=2)),
                    hovertemplate="%{x}<br>%{y:,.0f} unit<extra></extra>", secondary_y=True)
    gaya(fig, TINGGI, "GMV dan unit per bulan")
    sumbu_rupiah(fig, m["gmv"].max(), secondary_y=False)
    fig.update_yaxes(title_text="Unit", secondary_y=True, showgrid=False, tickformat=",d")
    st.plotly_chart(fig, width="stretch")
    st.caption("Batang = nilai penjualan, garis = jumlah unit terjual tiap bulan.")
with kanan, kartu("platform", height="stretch"):
    # grafik batang (bukan donat): panjang batang lebih mudah dibandingkan (Subbab 3.10)
    p = v.groupby("platform")["subtotal"].sum().sort_values()
    pct = p / p.sum() * 100
    fig = go.Figure(go.Bar(
        x=pct.values, y=list(pct.index), orientation="h",
        marker_color=[WARNA.get(i, WARNA["netral"]) for i in pct.index],
        text=[f"{persen(x)} · {rp_ringkas(g)}" for x, g in zip(pct.values, p.values)], textposition="outside",
        cliponaxis=False, customdata=p.map(rp_ringkas),
        hovertemplate="%{y}<br>%{customdata} · %{x:.1f}%<extra></extra>"))
    gaya(fig, TINGGI, "Kontribusi GMV per platform")
    fig.update_layout(showlegend=False, bargap=0.45)
    fig.update_xaxes(range=[0, 135], showticklabels=False, showgrid=False)
    fig.update_yaxes(showgrid=False)
    st.plotly_chart(fig, width="stretch")
    st.caption(f"Total GMV {rp_ringkas(p.sum())}.")

with kartu("top10"):
    atas = st.container(horizontal=True, vertical_alignment="bottom")
    atas.subheader("Produk teratas", anchor=False, width="stretch")
    n_top = atas.select_slider("Jumlah produk", options=list(range(3, 21)), value=10, width=260)
    st.caption("Produk dengan nilai penjualan terbesar pada periode ini; arahkan kursor ke nama untuk nama lengkap.")
    kelas = data_query("SELECT produk_key, kelas FROM hasil_abc")
    top = (v[~v["is_kemasan"]].groupby(["produk_key", "sku", "nama_produk"], as_index=False)
           .agg(unit=("jumlah", "sum"), gmv=("subtotal", "sum"))
           .sort_values("gmv", ascending=False).head(n_top).merge(kelas, on="produk_key", how="left"))
    top["kelas"] = top["kelas"].fillna("–")
    top["porsi"] = top["gmv"] / v[~v["is_kemasan"]]["subtotal"].sum() * 100
    tabel(top[["sku", "nama_produk", "unit", "gmv", "porsi", "kelas"]].rename(
        columns={"sku": "SKU", "nama_produk": "Produk", "unit": "Unit", "gmv": "GMV", "porsi": "Porsi GMV",
                 "kelas": "Kelas ABC*"}),
        format={"GMV": rupiah, "Porsi GMV": lambda x: persen(x)}, alt="Produk teratas menurut GMV")
    st.caption("*Kelas ABC memakai periode tetap di halaman Analisis produk, tidak mengikuti filter.")
    st.page_link("views/tren_produk.py", label="Lihat tren tiap produk di halaman Tren produk",
                 icon=":material/arrow_forward:")
