import io

import pandas as pd
import streamlit as st
from sqlalchemy import text

import config
from analysis.run_all import jalankan_analisis
from components.ui import angka, hapus_cache, rupiah
from database.db import get_engine, query
from etl.loader import run_etl
from etl.profiling import profile
from etl.reader import read_file, validate

engine = get_engine()
st.title("Manajemen data")
if st.session_state.get("peran") != "superadmin":  # pengaman tambahan; menu ini hanya didaftarkan untuk superadmin
    st.error("Halaman ini hanya untuk superadmin.")
    st.stop()
st.caption("Unggah ekspor BigSeller, isi stok dan lama barang datang per produk, serta rapikan data produk.")
tab1, tab2, tab3, tab4 = st.tabs([":material/cloud_upload: Unggah & ETL", ":material/history: Riwayat ETL",
                                  ":material/inventory_2: Parameter persediaan",
                                  ":material/sell: Pemetaan produk"])

# ------------------------------------------------------------------ Unggah & ETL
with tab1:
    files = st.file_uploader("Unggah file ekspor pesanan BigSeller (.xlsx)", type=["xlsx"],
                             accept_multiple_files=True)
    siap = []
    if files:
        sku_dikenal = set(query(engine, "SELECT sku FROM dim_produk")["sku"])
        jasa_dikenal = set(query(engine, "SELECT nama_jasa_kirim_asli FROM dim_pengiriman")["nama_jasa_kirim_asli"])
        for f in files:
            kunci = f"raw::{f.name}::{f.size}"
            if kunci not in st.session_state:  # baca sekali per file, tidak setiap rerun
                st.session_state[kunci] = read_file(io.BytesIO(f.getvalue()))
            raw = st.session_state[kunci]
            lolos, pesan = validate(raw)
            with st.expander(f"{'✅' if lolos else '❌'} {f.name}", expanded=True):
                for p in pesan:
                    (st.error if p.startswith("GAGAL") else st.warning)(p)
                if lolos:
                    p = profile(raw, sku_dikenal, jasa_dikenal)
                    c = st.columns(6)
                    c[0].metric("Baris", angka(p["baris"]))
                    c[1].metric("Pesanan unik", angka(p["pesanan"]))
                    c[2].metric("Tanggal awal", f"{p['tanggal_awal']:%d/%m/%Y}")
                    c[3].metric("Tanggal akhir", f"{p['tanggal_akhir']:%d/%m/%Y}")
                    c[4].metric("Total subtotal", rupiah(p["total_subtotal"], True), help=rupiah(p["total_subtotal"]))
                    c[5].metric("Baris toko lain", angka(p["baris_toko_lain"]))
                    k1, k2 = st.columns(2)
                    k1.markdown("**Status pesanan**")
                    k1.dataframe(p["status"], hide_index=True, width="stretch",
                                 column_config={"subtotal": st.column_config.NumberColumn("subtotal (Rp)", format="localized")})
                    k2.markdown("**Toko**")
                    k2.dataframe(p["toko"], hide_index=True, width="stretch")
                    st.caption(f"SKU unik: {p['sku_unik']} (SKU baru: {len(p['sku_baru'])}) · SKU kosong: "
                               f"{p['sku_kosong']} · jasa kirim: {p['jasa_kirim_unik']} (baru: {len(p['jasa_kirim_baru'])}) · "
                               f"kolom: {p['kolom']}. Kolom data pribadi pembeli tidak dibaca.")
                    if p["sku_baru"]:
                        st.caption("SKU baru: " + ", ".join(p["sku_baru"][:30]))
                    if len(p["nilai_kosong"]):
                        st.caption("Nilai kosong per kolom: " + ", ".join(
                            f"{r.kolom} ({r.jumlah_kosong})" for r in p["nilai_kosong"].itertuples()))
                    siap.append((f.name, raw))
    semua_lolos = bool(files) and len(siap) == len(files)
    jalan = st.button("Jalankan ETL", type="primary", disabled=not semua_lolos, icon=":material/play_arrow:",
                      help="ETL hanya berjalan saat tombol ini ditekan. Data pesanan yang sudah ada akan diganti, "
                           "bukan digandakan.")
    if jalan:  # ETL hanya dipicu tombol, tidak pada setiap rerun Streamlit
        hasil = []
        with st.status("Menjalankan ETL…", expanded=True) as s:
            for nama, raw in siap:
                st.write(f"Memuat {nama}…")
                hasil.append(run_etl(engine, raw, nama))
            st.write("Menghitung ulang KPI, Pareto, peramalan, dan SS/ROP…")
            if any(h["status"] == "BERHASIL" for h in hasil):
                jalankan_analisis(engine)
            hapus_cache()
            s.update(label="ETL selesai", state="complete")
        st.session_state["hasil_etl"] = hasil
    if st.session_state.get("hasil_etl"):
        st.markdown("**Laporan rekonsiliasi**")
        t = pd.DataFrame([{
            "File": h["nama_file"], "Status": h["status"], "Baris sumber": h["baris_sumber"],
            "Baris dimuat": h.get("baris_dimuat"), "Baris ditolak": h.get("baris_ditolak"),
            "Pesanan diganti": h.get("pesanan_diganti"), "Total sumber": rupiah(h["total_sumber"]),
            "Total dimuat": rupiah(h.get("total_dimuat")), "Selisih baris": h.get("selisih_baris"),
            "Selisih nilai": rupiah(h.get("selisih_nilai")), "Pesan": h["pesan"]} for h in st.session_state["hasil_etl"]])
        st.dataframe(t, hide_index=True, width="stretch")
    st.space("medium")
    if st.button("Hitung ulang analisis", icon=":material/refresh:"):
        with st.spinner("Menghitung…"):
            r = jalankan_analisis(engine)
        hapus_cache()
        st.success(f"Selesai: {r.get('kelas_a', 0)} SKU kelas A, {r.get('diramal', 0)} SKU diramal.")

# ------------------------------------------------------------------ Riwayat ETL
with tab2:
    log = query(engine, "SELECT * FROM etl_batch ORDER BY etl_batch_id DESC")
    if log.empty:
        st.info("Belum ada riwayat ETL.", icon=":material/history:")
    else:
        st.caption("Setiap baris adalah satu kali unggah file. Proses dinyatakan berhasil jika jumlah baris dan "
                   "subtotal yang dimuat sama dengan isi file.")
        for kol in ("waktu_mulai", "waktu_selesai"):
            if kol in log:
                log[kol] = pd.to_datetime(log[kol]).dt.strftime("%d/%m/%Y %H:%M").fillna("-")
        for kol in ("total_subtotal_sumber", "total_subtotal_dimuat", "total_subtotal_ditolak"):
            if kol in log:
                log[kol] = log[kol].map(lambda x: rupiah(x) if pd.notna(x) else "-")
        if "status" in log:
            log["status"] = log["status"].map({"BERHASIL": "Berhasil", "GAGAL": "Gagal"}).fillna(log["status"])
        nama_kolom = {"etl_batch_id": "No.", "nama_file": "Nama file", "waktu_mulai": "Mulai",
                      "waktu_selesai": "Selesai", "status": "Status", "baris_sumber": "Baris di file",
                      "baris_dimuat": "Baris dimuat", "baris_ditolak": "Baris ditolak",
                      "pesanan_diganti": "Pesanan diperbarui", "total_subtotal_sumber": "Subtotal di file",
                      "total_subtotal_dimuat": "Subtotal dimuat", "total_subtotal_ditolak": "Subtotal ditolak",
                      "pesan": "Keterangan"}
        st.dataframe(log.rename(columns=nama_kolom), hide_index=True, width="stretch")

# ------------------------------------------------------------------ Parameter persediaan
with tab3:
    st.markdown("Isi **stok saat ini**, **lead time (hari)**, dan **tingkat layanan** (0,90 / 0,95 / 0,99). "
                "Kolom yang dikosongkan berarti belum diketahui: lead time dan tingkat layanan memakai nilai bawaan "
                "(30 hari dan 95%, dapat diubah di halaman Prediksi), sedangkan tanpa stok saat ini status "
                "rekomendasi menjadi *Parameter belum lengkap*.")
    tmpl = query(engine, """SELECT d.sku, d.nama_produk, COALESCE(h.kelas,'-') AS kelas, d.is_eksklusif,
                            p.stok_saat_ini, p.lead_time_hari, p.tingkat_layanan, p.periode_tinjau_hari
                            FROM dim_produk d LEFT JOIN parameter_persediaan p USING (produk_key)
                            LEFT JOIN hasil_abc h USING (produk_key)
                            WHERE NOT d.is_kemasan AND d.sku <> :k ORDER BY kelas, d.sku""", {"k": config.SKU_KOSONG})
    buf = io.BytesIO()
    tmpl.to_excel(buf, index=False, sheet_name="parameter")
    st.download_button("Unduh templat parameter (.xlsx)", buf.getvalue(), "parameter_persediaan.xlsx",
                       icon=":material/download:")
    up = st.file_uploader("Unggah file parameter", type=["xlsx"], key="param")
    if up is not None and st.button("Simpan parameter", type="primary", icon=":material/save:"):
        p = pd.read_excel(up, dtype={"sku": str})
        wajib = {"sku", "stok_saat_ini", "lead_time_hari", "tingkat_layanan"}
        galat = []
        if not wajib.issubset(p.columns):
            galat.append("Kolom wajib: " + ", ".join(sorted(wajib)))
        else:
            kode = dict(query(engine, "SELECT sku, produk_key FROM dim_produk").values)
            p = p[p[["stok_saat_ini", "lead_time_hari", "tingkat_layanan"]].notna().any(axis=1)].copy()
            if "periode_tinjau_hari" not in p:
                p["periode_tinjau_hari"] = config.PERIODE_TINJAU
            for r in p.itertuples():
                if r.sku not in kode:
                    galat.append(f"SKU {r.sku} tidak dikenal")
                if pd.notna(r.stok_saat_ini) and r.stok_saat_ini < 0:
                    galat.append(f"{r.sku}: stok negatif")
                if pd.notna(r.lead_time_hari) and r.lead_time_hari <= 0:
                    galat.append(f"{r.sku}: lead time harus > 0")
                if pd.notna(r.tingkat_layanan) and round(float(r.tingkat_layanan), 2) not in config.NILAI_Z:
                    galat.append(f"{r.sku}: tingkat layanan harus 0,90 / 0,95 / 0,99")
        if galat:
            st.error("Parameter tidak disimpan:\n\n- " + "\n- ".join(galat[:20]))
        else:
            with engine.begin() as c:
                for r in p.itertuples():
                    c.execute(text("""
                        INSERT INTO parameter_persediaan(produk_key, stok_saat_ini, lead_time_hari, tingkat_layanan,
                                                         periode_tinjau_hari, diperbarui_pada)
                        VALUES (:k, :s, :l, :t, :T, now())
                        ON CONFLICT (produk_key) DO UPDATE SET stok_saat_ini=EXCLUDED.stok_saat_ini,
                          lead_time_hari=EXCLUDED.lead_time_hari, tingkat_layanan=EXCLUDED.tingkat_layanan,
                          periode_tinjau_hari=EXCLUDED.periode_tinjau_hari, diperbarui_pada=now()"""),
                        {"k": kode[r.sku],
                         "s": None if pd.isna(r.stok_saat_ini) else int(r.stok_saat_ini),
                         "l": None if pd.isna(r.lead_time_hari) else int(r.lead_time_hari),
                         "t": None if pd.isna(r.tingkat_layanan) else round(float(r.tingkat_layanan), 2),
                         "T": config.PERIODE_TINJAU if pd.isna(r.periode_tinjau_hari) else int(r.periode_tinjau_hari)})
            jalankan_analisis(engine)
            hapus_cache()
            st.success(f"{len(p)} parameter disimpan dan rekomendasi dihitung ulang.")

# ------------------------------------------------------------------ Pemetaan produk
with tab4:
    st.markdown("Ubah **brand**, **kategori**, dan penanda **eksklusif** (barang yang hanya tersedia dari China dan "
                "di Indonesia baru dijual toko ini). Nilai awal diisi otomatis dari nama produk.")
    prod = query(engine, "SELECT produk_key, sku, nama_produk, brand, kategori, is_eksklusif FROM dim_produk "
                         "WHERE NOT is_kemasan ORDER BY sku")
    edit = st.data_editor(prod, hide_index=True, width="stretch", disabled=["produk_key", "sku", "nama_produk"],
                          column_config={"produk_key": None, "is_eksklusif": st.column_config.CheckboxColumn("Eksklusif"),
                                         "brand": st.column_config.TextColumn("Brand", max_chars=50),
                                         "kategori": st.column_config.TextColumn("Kategori", max_chars=60)},
                          key="editor_produk")
    if st.button("Simpan pemetaan", type="primary", icon=":material/save:"):
        beda = edit.merge(prod, on="produk_key", suffixes=("", "_lama"))
        beda = beda[(beda["brand"] != beda["brand_lama"]) | (beda["kategori"] != beda["kategori_lama"]) |
                    (beda["is_eksklusif"] != beda["is_eksklusif_lama"])]
        with engine.begin() as c:
            for r in beda.itertuples():
                c.execute(text("UPDATE dim_produk SET brand=:b, kategori=:k, is_eksklusif=:e WHERE produk_key=:p"),
                          {"b": (r.brand or "Belum dipetakan").strip(), "k": (r.kategori or "Belum dipetakan").strip(),
                           "e": bool(r.is_eksklusif), "p": r.produk_key})
        hapus_cache()
        st.success(f"{len(beda)} produk diperbarui.")
