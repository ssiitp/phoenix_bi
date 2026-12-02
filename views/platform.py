import pandas as pd
import plotly.express as px
import streamlit as st

from analysis.kpi import hitung_kpi, kpi_bulanan
from components.ui import (TINGGI, WARNA, angka, butuh_data, filter_sidebar, gaya, kartu, pendek, persen, pita,
                           rp_ringkas, rupiah, sumbu_rupiah, valid)

st.title("Platform & pengiriman")
df = butuh_data()
cur, _, (a, b) = filter_sidebar(df)
st.caption(f"Periode {a:%d/%m/%Y} – {b:%d/%m/%Y}.")
v = valid(cur)
if v.empty:
    st.info("Tidak ada penjualan pada filter ini.", icon=":material/filter_alt_off:")
    st.stop()

rows = []
for p, g in cur.groupby("platform"):
    k = hitung_kpi(valid(g))
    semua = g["kunci_pesanan"].nunique()
    batal = g[~g["is_penjualan_valid"]]["kunci_pesanan"].nunique()
    rows.append({"Platform": p, "GMV": rupiah(k["gmv"]), "Kontribusi GMV": k["gmv"], "Unit": k["unit"],
                 "Pesanan": k["pesanan"], "AOV": rupiah(k["aov"]), "Rasio batal": persen(batal / semua * 100)})
t = pd.DataFrame(rows)
porsi = t.set_index("Platform")["Kontribusi GMV"] / t["Kontribusi GMV"].sum() * 100
t["Kontribusi GMV"] = porsi.map(persen).values
kirim = v.drop_duplicates("kunci_pesanan").groupby("ekspedisi").size()
kal = (f"**{porsi.idxmax()}** menyumbang **{persen(porsi.max())}** nilai penjualan" if len(porsi) > 1
       else f"Semua penjualan berasal dari **{porsi.index[0]}**")
if len(kirim):
    kal += f", dan jasa kirim paling sering dipakai adalah **{kirim.idxmax()}** ({angka(kirim.max())} pesanan)"
pita(kal + ".")
with kartu("perbandingan"):
    st.subheader("Perbandingan platform", anchor=False)
    st.caption("Rasio batal = bagian pesanan yang dibatalkan di platform tersebut.")
    st.dataframe(t, hide_index=True, width="stretch")

kiri, kanan = st.columns(2)
with kiri, kartu("gmv_platform", height="stretch"):
    m = pd.concat([kpi_bulanan(g).assign(platform=p) for p, g in v.groupby("platform")])
    m["gmv_teks"] = m["gmv"].map(rp_ringkas)
    fig = px.line(m, x="bulan", y="gmv", color="platform", markers=True, color_discrete_map=WARNA,
                  custom_data=["gmv_teks"], labels={"gmv": "GMV", "bulan": "", "platform": "Platform"},
                  line_shape="spline")
    fig.update_traces(line_width=2.5, marker=dict(size=6),
                      hovertemplate="%{fullData.name} · %{x}<br>GMV %{customdata[0]}<extra></extra>")
    gaya(fig, TINGGI, "GMV per bulan per platform")
    sumbu_rupiah(fig, m["gmv"].max(), title_text="")
    st.plotly_chart(fig, width="stretch")
with kanan, kartu("ekspedisi", height="stretch"):
    e = kirim.sort_values()
    fig = px.bar(x=e.values, y=[pendek(i) for i in e.index], orientation="h",
                 labels={"x": "Jumlah pesanan", "y": ""}, color_discrete_sequence=[WARNA["utama"]], text=e.values,
                 custom_data=[list(e.index)])
    fig.update_traces(textposition="outside", cliponaxis=False,
                      hovertemplate="%{customdata[0]}<br>%{x:,.0f} pesanan<extra></extra>")
    gaya(fig, TINGGI, "Pesanan per ekspedisi")
    fig.update_xaxes(showgrid=True, gridcolor="#E6EAF2", range=[0, e.max() * 1.15])
    fig.update_yaxes(showgrid=False)
    st.plotly_chart(fig, width="stretch")

with kartu("layanan"):
    st.subheader("Jenis layanan pengiriman", anchor=False)
    pes = v.drop_duplicates("kunci_pesanan")
    t = (pes.groupby(["ekspedisi", "jenis_layanan"]).size().reset_index(name="Pesanan")
         .sort_values("Pesanan", ascending=False))
    t["% Pesanan"] = t["Pesanan"] / t["Pesanan"].sum() * 100
    st.dataframe(t.rename(columns={"ekspedisi": "Ekspedisi", "jenis_layanan": "Jenis layanan"}),
                 hide_index=True, width="stretch",
                 column_config={"% Pesanan": st.column_config.ProgressColumn(
                     format="%.1f%%", min_value=0, max_value=float(t["% Pesanan"].max()))})
