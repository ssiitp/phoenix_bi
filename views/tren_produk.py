import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from analysis.kpi import bulan_lengkap_terakhir, pertumbuhan
from analysis.pareto import data_produk
from components.ui import (TINGGI, WARNA, angka, bulan_tahun, butuh_data, data_query, filter_sidebar, gaya, kartu,
                           pendek, persen, potong_nama, rp_ringkas, rupiah, sumbu_rupiah, tabel, valid)

UNIT, GMV = "Jumlah unit terjual", "Nilai penjualan (GMV)"


def md(teks) -> str:
    return str(teks).replace("\\", "\\\\").replace("$", "\\$").replace("*", "\\*").replace("_", "\\_")


st.title("Tren produk")
df = butuh_data()
cur, _, (a, b) = filter_sidebar(df)
st.caption(f"Periode {a:%d/%m/%Y} – {b:%d/%m/%Y} · penjualan tiap produk (tanpa kemasan).")
v = data_produk(valid(cur))
if v.empty:
    st.info("Tidak ada penjualan pada filter ini.", icon=":material/filter_alt_off:")
    st.stop()

produk = (v.groupby("produk_key", as_index=False)
          .agg(sku=("sku", "first"), nama_produk=("nama_produk", "first"), unit=("jumlah", "sum"),
               gmv=("subtotal", "sum")))
nama = produk.set_index("produk_key")["nama_produk"].to_dict()

# ---------------------------------------------------------------- 1. produk terlaris
with kartu("top_n"):
    st.subheader("Produk terlaris", anchor=False)
    st.caption("Produk yang paling laku pada periode ini; arahkan kursor ke batang untuk nama lengkap.")
    k1, k2 = st.columns([1, 1], vertical_alignment="bottom")
    n = k1.select_slider("Jumlah produk yang ditampilkan", options=list(range(3, 21)), value=10)
    dasar = k2.radio("Urutkan berdasarkan", [GMV, UNIT], horizontal=True)
    dasar_kecil = dasar[0].lower() + dasar[1:]
    kolom = "gmv" if dasar == GMV else "unit"
    urut = produk.sort_values([kolom, "sku"], ascending=[False, True]).reset_index(drop=True)
    top = urut.head(n).copy()
    top["label"] = top["nama_produk"].map(pendek)
    # label sumbu unik walau dua produk punya nama awal yang sama
    top.loc[top["label"].duplicated(keep=False), "label"] = top["label"] + " (" + top["sku"] + ")"
    top["teks"] = top[kolom].map(rp_ringkas if kolom == "gmv" else (lambda x: angka(x)))
    top["gmv_teks"] = top["gmv"].map(rp_ringkas)
    fig = go.Figure(go.Bar(
        x=top[kolom], y=top["label"], orientation="h", marker_color=WARNA["utama"], text=top["teks"],
        textposition="outside", cliponaxis=False, customdata=top[["nama_produk", "sku", "unit", "gmv_teks"]],
        hovertemplate="<b>%{customdata[0]}</b><br>SKU %{customdata[1]}<br>Unit terjual %{customdata[2]:,.0f}"
                      "<br>GMV %{customdata[3]}<extra></extra>"))
    gaya(fig, max(TINGGI, 32 * len(top) + 110), f"Top {n} menurut {'GMV' if kolom == 'gmv' else 'unit'}")
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(showgrid=True, gridcolor="#EEF1F7", showticklabels=False,
                     range=[0, top[kolom].max() * 1.18])
    st.plotly_chart(fig, width="stretch")

    kelas = data_query("SELECT produk_key, kelas FROM hasil_abc")
    t = top.merge(kelas, on="produk_key", how="left")
    t["kelas"] = t["kelas"].fillna("–")
    t["porsi"] = t[kolom] / produk[kolom].sum() * 100
    t.insert(0, "peringkat", range(1, len(t) + 1))
    t["GMV"] = t["gmv"].map(rupiah)
    t = potong_nama(t, "nama_produk")[["peringkat", "nama_produk", "sku", "unit", "GMV", "porsi", "kelas"]]
    st.dataframe(t.rename(columns={"peringkat": "Peringkat", "nama_produk": "Nama produk", "sku": "SKU",
                                   "unit": "Unit terjual", "GMV": "Nilai penjualan (GMV)", "kelas": "Kelas ABC*"}),
                 hide_index=True, width="stretch",
                 column_config={"porsi": st.column_config.NumberColumn(
                     "% dari total", format="%.1f%%",
                     help=f"Bagian produk ini dari total {dasar_kecil} semua produk pada periode ini.")})
    st.caption("*Kelas ABC memakai periode tetap di halaman Analisis produk: A = prioritas, B = menengah, "
               "C = kontribusi kecil.")

# ---------------------------------------------------------------- 2. tren per produk
akhir = bulan_lengkap_terakhir(pd.Timestamp(b))
awal_penuh = pd.Timestamp(a).to_period("M") + (0 if pd.Timestamp(a).day == 1 else 1)

with kartu("tren_per_produk"):
    st.subheader("Tren penjualan per produk", anchor=False)
    st.caption("Pilih sampai 5 produk untuk melihat naik-turunnya penjualan tiap bulan.")
    k1, k2 = st.columns([2, 1], vertical_alignment="bottom")
    pilih = k1.multiselect("Pilih produk (maksimal 5)", urut["produk_key"].tolist(),
                           default=urut["produk_key"].head(3).tolist(), max_selections=5,
                           format_func=lambda k: nama[k], placeholder="Pilih produk…", key="pilih_produk",
                           help="Daftar diurutkan dari penjualan terbesar (sesuai pilihan urutan di atas).")
    tampil = k2.radio("Tampilkan", ["Unit terjual", GMV], horizontal=True)
    ukur = "jumlah" if tampil == "Unit terjual" else "subtotal"
    if not pilih:
        st.info("Pilih minimal satu produk untuk melihat trennya.", icon=":material/touch_app:")
    else:
        bulan = pd.period_range(v["bulan_periode"].min(), v["bulan_periode"].max(), freq="M")
        seri = (v[v["produk_key"].isin(pilih)].groupby(["produk_key", "bulan_periode"])[ukur].sum()
                .unstack(fill_value=0).reindex(index=pilih, columns=bulan, fill_value=0)
                .rename_axis(index="produk_key", columns="bulan_periode"))
        data = seri.stack().rename("nilai").reset_index()
        data["bulan"] = data["bulan_periode"].dt.to_timestamp()
        data["Produk"] = data["produk_key"].map(lambda k: pendek(nama[k]))
        data["nama_lengkap"] = data["produk_key"].map(nama)
        data["teks"] = data["nilai"].map(rp_ringkas if ukur == "subtotal" else (lambda x: f"{angka(x)} unit"))
        fig = px.line(data, x="bulan", y="nilai", color="Produk", markers=True,
                      custom_data=["nama_lengkap", "teks"], labels={"bulan": "", "nilai": tampil})
        fig.update_traces(line_width=2.5, marker=dict(size=6),
                          hovertemplate="<b>%{customdata[0]}</b><br>%{x|%b %Y}: %{customdata[1]}<extra></extra>")
        gaya(fig, TINGGI + 40, f"{'Unit' if ukur == 'jumlah' else 'GMV'} per bulan")
        fig.update_layout(legend=dict(orientation="h", yanchor="top", y=-0.1, xanchor="left", x=0, title_text=""),
                          margin=dict(b=8))
        if ukur == "jumlah":
            fig.update_yaxes(title_text="Unit terjual", tickformat=",d")
        else:
            sumbu_rupiah(fig, data["nilai"].max(), title_text="")
        st.plotly_chart(fig, width="stretch")

        if akhir - 1 < awal_penuh:
            st.caption("Periode yang dipilih belum mencakup dua bulan lengkap, jadi perbandingan bulanan belum dapat "
                       "dibuat.")
        else:
            fmt = (lambda x: f"{angka(x)} unit") if ukur == "jumlah" else (lambda x: rupiah(x))
            for k in pilih:
                ini = float(seri.loc[k].get(akhir, 0))
                lalu = float(seri.loc[k].get(akhir - 1, 0))
                p = pertumbuhan(ini, lalu)
                if ini == 0 and lalu == 0:
                    banding = "sama seperti bulan sebelumnya, **tidak ada penjualan**"
                elif p is None:
                    banding = "tidak dapat dibandingkan karena bulan sebelumnya tidak ada penjualan"
                elif p == 0:
                    banding = "**sama** dengan bulan sebelumnya"
                else:
                    banding = f"**{'naik' if p > 0 else 'turun'} {persen(abs(p))}** dibanding bulan sebelumnya"
                st.markdown(f"- Penjualan **{md(nama[k])}** pada **{bulan_tahun(akhir.to_timestamp())}**: "
                            f"**{fmt(ini)}**, {banding} ({bulan_tahun((akhir - 1).to_timestamp())}: {fmt(lalu)}).")

# ---------------------------------------------------------------- 3. produk naik dan turun
with kartu("naik_turun"):
    st.subheader("Produk yang naik dan turun", anchor=False)
    if akhir - 5 < awal_penuh:
        st.caption("Perbandingan butuh minimal 6 bulan lengkap dalam periode yang dipilih. Perluas periode di filter "
                   "sidebar.")
    else:
        baru, lama = [akhir - 2, akhir - 1, akhir], [akhir - 5, akhir - 4, akhir - 3]
        teks_baru = f"{bulan_tahun(baru[0].to_timestamp())} – {bulan_tahun(baru[-1].to_timestamp())}"
        teks_lama = f"{bulan_tahun(lama[0].to_timestamp())} – {bulan_tahun(lama[-1].to_timestamp())}"
        st.caption(f"Unit terjual 3 bulan terakhir (**{teks_baru}**) dibandingkan dengan 3 bulan sebelumnya "
                   f"(**{teks_lama}**). Arahkan kursor ke nama untuk nama lengkap.")
        u = v.groupby(["produk_key", "bulan_periode"])["jumlah"].sum().unstack(fill_value=0)
        bd = pd.DataFrame({"baru": u.reindex(columns=baru, fill_value=0).sum(axis=1),
                           "lama": u.reindex(columns=lama, fill_value=0).sum(axis=1)})
        bd = bd[(bd["baru"] >= 1) | (bd["lama"] >= 1)].copy()
        bd["selisih"] = bd["baru"] - bd["lama"]
        bd["persen"] = pd.to_numeric(pd.Series([pertumbuhan(x, y) for x, y in zip(bd["baru"], bd["lama"])],
                                               index=bd.index, dtype="object"), errors="coerce")
        bd["Produk"] = bd.index.map(nama)

        def singkat(periode):
            """Judul kolom pendek: "Feb–Apr 2026" (atau "Nov 2025–Jan 2026" jika beda tahun)."""
            a_, z_ = periode[0], periode[-1]
            bln = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
            if a_.year == z_.year:
                return f"{bln[a_.month - 1]}–{bln[z_.month - 1]} {z_.year}"
            return f"{bln[a_.month - 1]} {a_.year}–{bln[z_.month - 1]} {z_.year}"

        def perubahan(r):
            pr = "baru terjual" if pd.isna(r.persen) else f"{r.persen:+.1f}%".replace(".", ",").replace(",0%", "%")
            return f"{'▲' if r.selisih > 0 else '▼'} {r.selisih:+.0f} unit ({pr})".replace("-", "−")

        bd["Perubahan"] = [perubahan(r) for r in bd.itertuples()]
        kolom_tabel = {"Produk": "Produk", "lama": singkat(lama), "baru": singkat(baru), "Perubahan": "Perubahan"}
        kiri, kanan = st.columns(2, gap="large")
        for kol, judul, data, ikon in (
                (kiri, "5 produk paling naik", bd[bd["selisih"] > 0].sort_values("selisih", ascending=False),
                 ":material/trending_up:"),
                (kanan, "5 produk paling turun", bd[bd["selisih"] < 0].sort_values("selisih"),
                 ":material/trending_down:")):
            with kol:
                st.markdown(f"**{ikon} {judul}**")
                if data.empty:
                    st.caption("Tidak ada produk.")
                else:
                    tabel(data.head(5)[list(kolom_tabel)].rename(columns=kolom_tabel), alt=judul)
