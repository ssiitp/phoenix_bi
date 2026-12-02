import pandas as pd
import plotly.express as px
import streamlit as st

from analysis.kpi import kpi_bulanan
from components.ui import (TAHUN_WARNA, TINGGI, WARNA, angka, butuh_data, filter_sidebar, gaya, kartu, pita,
                           rp_ringkas, sumbu_rupiah, valid)

st.title("Tren penjualan")
df = butuh_data()
cur, _, (a, b) = filter_sidebar(df)
st.caption(f"Periode {a:%d/%m/%Y} – {b:%d/%m/%Y}.")
v = valid(cur)
if v.empty:
    st.info("Tidak ada penjualan pada filter ini.", icon=":material/filter_alt_off:")
    st.stop()

m = kpi_bulanan(v)
m["tahun"] = m["bulan_periode"].dt.year.astype(str)
m["bulan_ke"] = m["bulan_periode"].dt.month
nama_bln = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
m["nama_bulan"] = m["bulan_ke"].map(lambda i: nama_bln[i - 1])
m["gmv_teks"] = m["gmv"].map(rp_ringkas)

terbaik = m.loc[m["gmv"].idxmax()]
pita(f"Bulan paling ramai: **{terbaik['nama_bulan']} {terbaik['tahun']}** dengan penjualan "
     f"**{rp_ringkas(terbaik['gmv'])}** ({angka(terbaik['unit'])} unit).")

with kartu("gmv_tahun"):
    fig = px.bar(m, x="nama_bulan", y="gmv", color="tahun", barmode="group", custom_data=["gmv_teks"],
                 category_orders={"nama_bulan": nama_bln},
                 labels={"gmv": "GMV", "nama_bulan": "Bulan", "tahun": "Tahun"},
                 color_discrete_sequence=TAHUN_WARNA[-m["tahun"].nunique():])
    fig.update_traces(hovertemplate="%{x} %{fullData.name}<br>GMV %{customdata[0]}<extra></extra>")
    gaya(fig, TINGGI, "GMV per bulan, dibandingkan antartahun")
    fig.update_layout(bargap=0.25, bargroupgap=0.08)
    sumbu_rupiah(fig, m["gmv"].max(), title_text="")
    st.plotly_chart(fig, width="stretch")
    st.caption("Batang lebih tinggi dari tahun sebelumnya pada bulan yang sama berarti penjualan bulan itu tumbuh.")

kiri, kanan = st.columns(2)
with kiri, kartu("hari", height="stretch"):
    hari = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
    pes = v.drop_duplicates("kunci_pesanan").groupby("nama_hari").size()
    kal = pd.Series(pd.date_range(a, b).day_name()).map(
        {"Monday": "Senin", "Tuesday": "Selasa", "Wednesday": "Rabu", "Thursday": "Kamis", "Friday": "Jumat",
         "Saturday": "Sabtu", "Sunday": "Minggu"}).value_counts()
    rata = (pes / kal).reindex(hari).fillna(0)
    puncak = rata.idxmax()
    fig = px.bar(x=rata.index, y=rata.values, labels={"x": "", "y": "Pesanan per hari"},
                 color=[("Tertinggi" if h == puncak else "Lainnya") for h in rata.index],
                 color_discrete_map={"Tertinggi": WARNA["kedua"], "Lainnya": WARNA["utama"]})
    fig.update_traces(hovertemplate="%{x}<br>%{y:,.1f} pesanan per hari<extra></extra>")
    gaya(fig, TINGGI, "Pesanan per hari dalam seminggu")
    fig.update_layout(showlegend=False)
    st.plotly_chart(fig, width="stretch")
    st.caption(f"Hari paling ramai: **{puncak}** (rata-rata {angka(rata.max(), 1)} pesanan).")
with kanan, kartu("ringkasan_bulanan", height="stretch"):
    st.subheader("Ringkasan bulanan", anchor=False)
    t = m[["bulan", "gmv", "unit", "pesanan", "aov"]].rename(columns={
        "bulan": "Bulan", "gmv": "GMV (Rp)", "unit": "Unit", "pesanan": "Pesanan", "aov": "AOV (Rp)"})
    st.dataframe(t, hide_index=True, width="stretch", height=TINGGI - 60,
                 column_config={"GMV (Rp)": st.column_config.NumberColumn(format="localized"),
                                "AOV (Rp)": st.column_config.NumberColumn(format="localized")})
    st.download_button("Unduh CSV", t.to_csv(index=False).encode("utf-8"), "ringkasan_bulanan.csv", "text/csv",
                       icon=":material/download:")
