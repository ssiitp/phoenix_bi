import streamlit as st
from plotly.subplots import make_subplots

import config
from components.ui import TINGGI, WARNA, bulan_tahun, data_query, gaya, kartu, persen, pita, rp_ringkas, rupiah, \
    sumbu_rupiah, tabel

st.title("Analisis produk (Pareto ABC)")
abc = data_query("""SELECT h.*, d.sku, d.nama_produk, d.brand, d.kategori, d.is_eksklusif
                    FROM hasil_abc h JOIN dim_produk d USING (produk_key)
                    ORDER BY h.persen_kumulatif""")
if abc.empty:
    st.info("Hasil analisis belum tersedia. Jalankan ETL di halaman Manajemen data.", icon=":material/hourglass_empty:")
    st.stop()
abc["urutan"] = range(1, len(abc) + 1)
aw, ak = abc["periode_awal"].iloc[0], abc["periode_akhir"].iloc[0]
st.caption(f":material/event: Periode tetap **{bulan_tahun(aw)} – {bulan_tahun(ak)}** ({config.PARETO_BULAN} bulan "
           "lengkap terakhir), tidak mengikuti filter.")
total = abc["gmv"].sum()
# Persentase dihitung ulang dari GMV agar tidak terjadi pembulatan ganda (tabel hasil menyimpan 3 desimal).
abc["persen_kontribusi"] = abc["gmv"].astype(float) / float(total) * 100 if total else 0.0
abc["persen_kumulatif"] = abc["persen_kontribusi"].cumsum()
judul_kelas = {"A": "Kelas A — produk prioritas", "B": "Kelas B — produk menengah", "C": "Kelas C — kontribusi kecil"}
for kol, k in zip(st.columns(3), "ABC"):
    s = abc[abc["kelas"] == k]
    with kol, kartu(f"kpi_kelas_{k}"):
        st.metric(judul_kelas[k], f"{len(s)} SKU",
                  help={"A": f"Menyumbang sampai {config.BATAS_A:.0f}% nilai penjualan. Jaga stoknya selalu ada.",
                        "B": f"Menyumbang {config.BATAS_A:.0f}–{config.BATAS_B:.0f}% nilai penjualan.",
                        "C": f"Sisa {100 - config.BATAS_B:.0f}% nilai penjualan; stok secukupnya."}[k])
        porsi = s["gmv"].sum() / total * 100
        st.progress(min(int(round(porsi)), 100), text=f"{persen(porsi)} dari nilai penjualan")

a_ = abc[abc["kelas"] == "A"]
pita(f"Hanya **{len(a_)} dari {len(abc)} SKU** (kelas A) menyumbang **{persen(a_['gmv'].sum() / total * 100)}** "
     "nilai penjualan, jadi stok produk inilah yang paling perlu dijaga.")

with kartu("pareto"):
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_bar(x=abc["urutan"], y=abc["gmv"], marker_color=[WARNA[k] for k in abc["kelas"]], name="GMV",
                customdata=abc[["sku", "nama_produk", "kelas"]].assign(g=abc["gmv"].map(rp_ringkas)),
                hovertemplate="<b>%{customdata[1]}</b><br>SKU %{customdata[0]} · Kelas %{customdata[2]}<br>"
                              "GMV %{customdata[3]}<extra></extra>")
    fig.add_scatter(x=abc["urutan"], y=abc["persen_kumulatif"], mode="lines+markers", name="% kumulatif",
                    line=dict(color=WARNA["kedua"], width=2.5),
                    marker=dict(size=5, color="#FFFFFF", line=dict(color=WARNA["kedua"], width=1.5)),
                    hovertemplate="Kumulatif %{y:.1f}%<extra></extra>", secondary_y=True)
    for y in (config.BATAS_A, config.BATAS_B):
        fig.add_shape(type="line", xref="paper", x0=0, x1=1, yref="y2", y0=y, y1=y,
                      line=dict(dash="dash", color=WARNA["netral"], width=1))
        fig.add_annotation(xref="paper", x=1, yref="y2", y=y, text=f"{y:.0f}%", showarrow=False, yshift=9,
                           xanchor="right", font=dict(color=WARNA["netral"], size=11))
    gaya(fig, TINGGI, "Diagram Pareto GMV per SKU")
    fig.update_layout(showlegend=False, bargap=0.2, xaxis=dict(title="Urutan SKU (terbesar → terkecil)", dtick=5))
    sumbu_rupiah(fig, abc["gmv"].max(), secondary_y=False)
    fig.update_yaxes(title_text="% kumulatif", range=[0, 105], secondary_y=True, showgrid=False)
    st.plotly_chart(fig, width="stretch")
    st.caption("Batang = penjualan tiap SKU (navy = A, oranye = B, abu = C); garis oranye = total yang terkumpul.")

with kartu("daftar_sku"):
    atas = st.container(horizontal=True, vertical_alignment="bottom")
    atas.subheader("Daftar SKU", anchor=False, width="stretch")
    kelas = atas.pills("Tampilkan kelas", ["A", "B", "C"], default=["A", "B", "C"], selection_mode="multi",
                       label_visibility="collapsed")
    st.caption("Arahkan kursor ke nama produk atau brand untuk melihat nama lengkap.")
    t = abc.assign(Eksklusif=abc["is_eksklusif"].map({True: "Ya", False: ""}))
    tabel(t[t["kelas"].isin(kelas or [])][["sku", "nama_produk", "brand", "unit", "gmv", "persen_kontribusi",
                                            "persen_kumulatif", "kelas", "Eksklusif"]]
          .rename(columns={"sku": "SKU", "nama_produk": "Produk", "brand": "Brand", "unit": "Unit", "gmv": "GMV",
                           "persen_kontribusi": "Kontribusi", "persen_kumulatif": "Kumulatif", "kelas": "Kelas"}),
          nama=("Produk", "Brand"),
          format={"GMV": rupiah, "Kontribusi": lambda x: persen(x, 2), "Kumulatif": lambda x: persen(x, 2)},
          alt="Daftar SKU dan kelas ABC")
