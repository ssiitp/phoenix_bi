"""Pemuatan ke data mart dalam satu transaksi + rekonsiliasi + log (proses 2.4–2.5)."""
from datetime import datetime

import pandas as pd
from sqlalchemy import text

import config
from etl.mapping import tebak_brand, tebak_kategori
from etl.transform import transform

NAMA_HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
NAMA_BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
              "September", "Oktober", "November", "Desember"]


class RekonsiliasiError(Exception):
    pass


def _dim_waktu_rows(t_min, t_max):
    rows = []
    for d in pd.date_range(t_min.normalize(), t_max.normalize(), freq="D"):
        rows.append(dict(waktu_key=int(d.strftime("%Y%m%d")), tanggal=d.date(), hari_ke=d.isoweekday(),
                         nama_hari=NAMA_HARI[d.weekday()], minggu_ke=int(d.isocalendar().week), bulan=d.month,
                         nama_bulan=NAMA_BULAN[d.month - 1], kuartal=(d.month - 1) // 3 + 1, tahun=d.year,
                         is_akhir_pekan=d.weekday() >= 5))
    return rows


def run_etl(engine, raw: pd.DataFrame, nama_file: str, _uji_gagal: bool = False) -> dict:
    """Menjalankan ETL untuk satu file. Mengembalikan ringkasan rekonsiliasi.
    Jika terjadi kesalahan apa pun, seluruh perubahan di-rollback dan log GAGAL dicatat."""
    mulai = datetime.now()
    df = transform(raw)
    sumber_baris = len(df)
    sumber_total = float(pd.to_numeric(df["subtotal"], errors="coerce").fillna(0).sum())
    ok = df[df["alasan_tolak"] == ""].copy()
    tolak = df[df["alasan_tolak"] != ""]
    total_tolak = float(tolak["subtotal"].fillna(0).sum())
    try:
        with engine.begin() as c:
            batch_id = c.execute(text("""
                INSERT INTO etl_batch(nama_file, waktu_mulai, status, baris_sumber, total_subtotal_sumber)
                VALUES (:f, :m, 'BERHASIL', :b, :t) RETURNING etl_batch_id"""),
                {"f": nama_file[:150], "m": mulai, "b": sumber_baris, "t": sumber_total}).scalar_one()

            # --- dimensi ---
            plat = ok[["platform", "nama_toko", "is_toko_phoenix"]].drop_duplicates()
            c.execute(text("""INSERT INTO dim_platform(nama_platform, nama_toko, is_toko_phoenix)
                              VALUES (:platform, :nama_toko, :is_toko_phoenix)
                              ON CONFLICT (nama_platform, nama_toko) DO NOTHING"""), plat.to_dict("records"))
            st = [{"s": s, "v": s != config.STATUS_BATAL} for s in ok["status_pesanan"].unique()]
            c.execute(text("""INSERT INTO dim_status(status_pesanan, is_penjualan_valid) VALUES (:s, :v)
                              ON CONFLICT (status_pesanan) DO NOTHING"""), st)
            kirim = ok[["jasa_kirim", "ekspedisi", "jenis_layanan"]].drop_duplicates("jasa_kirim")
            c.execute(text("""INSERT INTO dim_pengiriman(nama_jasa_kirim_asli, ekspedisi, jenis_layanan)
                              VALUES (:jasa_kirim, :ekspedisi, :jenis_layanan)
                              ON CONFLICT (nama_jasa_kirim_asli) DO NOTHING"""), kirim.to_dict("records"))
            prod = ok[["sku", "nama_produk", "is_kemasan"]].drop_duplicates("sku").copy()
            prod["brand"] = prod["nama_produk"].map(tebak_brand)
            prod["kategori"] = prod["nama_produk"].map(tebak_kategori)
            # SCD tipe 1: nama produk ditimpa; brand/kategori/eksklusif hasil pemetaan pemilik dipertahankan
            c.execute(text("""INSERT INTO dim_produk(sku, nama_produk, brand, kategori, is_kemasan)
                              VALUES (:sku, :nama_produk, :brand, :kategori, :is_kemasan)
                              ON CONFLICT (sku) DO UPDATE SET nama_produk = EXCLUDED.nama_produk,
                                                              is_kemasan = EXCLUDED.is_kemasan"""),
                      prod.to_dict("records"))
            if len(ok):
                c.execute(text("""INSERT INTO dim_waktu VALUES (:waktu_key, :tanggal, :hari_ke, :nama_hari, :minggu_ke,
                                  :bulan, :nama_bulan, :kuartal, :tahun, :is_akhir_pekan)
                                  ON CONFLICT (waktu_key) DO NOTHING"""),
                          _dim_waktu_rows(ok["waktu_pesanan"].min(), ok["waktu_pesanan"].max()))

            # --- lookup kunci dimensi ---
            kp = {(r.nama_platform, r.nama_toko): r.platform_key for r in c.execute(text(
                "SELECT platform_key, nama_platform, nama_toko FROM dim_platform"))}
            ks = dict(c.execute(text("SELECT status_pesanan, status_key FROM dim_status")).all())
            kk = dict(c.execute(text("SELECT nama_jasa_kirim_asli, pengiriman_key FROM dim_pengiriman")).all())
            kr = dict(c.execute(text("SELECT sku, produk_key FROM dim_produk")).all())
            ok["platform_key"] = [kp[(p, t)] for p, t in zip(ok["platform"], ok["nama_toko"])]

            # --- ganti per pesanan: hapus baris lama milik pesanan yang ada di file ---
            diganti = 0
            for pk, grp in ok.groupby("platform_key"):
                nomor = list(grp["no_pesanan"].unique())
                diganti += c.execute(text("""SELECT COUNT(DISTINCT no_pesanan) FROM fakta_penjualan
                                             WHERE platform_key=:p AND no_pesanan = ANY(:n)"""),
                                     {"p": int(pk), "n": nomor}).scalar_one()
                c.execute(text("DELETE FROM fakta_penjualan WHERE platform_key=:p AND no_pesanan = ANY(:n)"),
                          {"p": int(pk), "n": nomor})

            fakta = pd.DataFrame({
                "platform_key": ok["platform_key"].astype(int), "no_pesanan": ok["no_pesanan"],
                "urutan_baris": ok["urutan_baris"].astype(int),
                "waktu_key": ok["waktu_pesanan"].dt.strftime("%Y%m%d").astype(int),
                "produk_key": ok["sku"].map(kr).astype(int), "pengiriman_key": ok["jasa_kirim"].map(kk).astype(int),
                "status_key": ok["status_pesanan"].map(ks).astype(int), "etl_batch_id": batch_id,
                "waktu_pesanan": ok["waktu_pesanan"].dt.to_pydatetime(), "jumlah": ok["jumlah"].astype(int),
                "harga_satuan": ok["harga_satuan"].astype(float), "subtotal": ok["subtotal"].astype(float)})
            if _uji_gagal:  # hanya untuk pengujian rollback (BB09)
                fakta = fakta.iloc[: len(fakta) // 2]
            c.execute(text("""INSERT INTO fakta_penjualan(platform_key, no_pesanan, urutan_baris, waktu_key, produk_key,
                              pengiriman_key, status_key, etl_batch_id, waktu_pesanan, jumlah, harga_satuan, subtotal)
                              VALUES (:platform_key, :no_pesanan, :urutan_baris, :waktu_key, :produk_key, :pengiriman_key,
                              :status_key, :etl_batch_id, :waktu_pesanan, :jumlah, :harga_satuan, :subtotal)"""),
                      fakta.to_dict("records"))

            # --- rekonsiliasi ---
            dimuat, total_dimuat = c.execute(text("""SELECT COUNT(*), COALESCE(SUM(subtotal),0)::float
                                                     FROM fakta_penjualan WHERE etl_batch_id=:b"""),
                                             {"b": batch_id}).one()
            selisih_baris = sumber_baris - (dimuat + len(tolak))
            selisih_nilai = round(sumber_total - (total_dimuat + total_tolak), 2)
            if selisih_baris != 0 or abs(selisih_nilai) > 0.005:
                raise RekonsiliasiError(f"Rekonsiliasi gagal: selisih {selisih_baris} baris dan Rp{selisih_nilai:,.2f}")
            pesan = (f"{len(tolak)} baris ditolak: " + "; ".join(
                f"baris {b} ({a})" for b, a in zip(tolak["baris_file"].head(20), tolak["alasan_tolak"].head(20)))
                     ) if len(tolak) else "OK"
            c.execute(text("""UPDATE etl_batch SET waktu_selesai=:s, baris_dimuat=:d, baris_ditolak=:t,
                              pesanan_diganti=:g, total_subtotal_dimuat=:v, total_subtotal_ditolak=:vt, pesan=:p
                              WHERE etl_batch_id=:b"""),
                      {"s": datetime.now(), "d": dimuat, "t": len(tolak), "g": diganti, "v": total_dimuat,
                       "vt": total_tolak, "p": pesan[:2000], "b": batch_id})
        return dict(status="BERHASIL", etl_batch_id=batch_id, nama_file=nama_file, baris_sumber=sumber_baris,
                    baris_dimuat=int(dimuat), baris_ditolak=len(tolak), pesanan_diganti=int(diganti),
                    total_sumber=sumber_total, total_dimuat=float(total_dimuat), total_ditolak=total_tolak,
                    selisih_baris=selisih_baris, selisih_nilai=selisih_nilai, pesan=pesan,
                    baris_toko_lain=int((~ok["is_toko_phoenix"]).sum()),
                    subtotal_tidak_cocok=int((~ok["subtotal_cocok"]).sum()))
    except Exception as e:  # transaksi sudah di-rollback oleh engine.begin()
        with engine.begin() as c:
            c.execute(text("""INSERT INTO etl_batch(nama_file, waktu_mulai, waktu_selesai, status, baris_sumber,
                              total_subtotal_sumber, pesan) VALUES (:f, :m, :s, 'GAGAL', :b, :t, :p)"""),
                      {"f": nama_file[:150], "m": mulai, "s": datetime.now(), "b": sumber_baris,
                       "t": sumber_total, "p": f"{type(e).__name__}: {e}"[:2000]})
        return dict(status="GAGAL", nama_file=nama_file, baris_sumber=sumber_baris, total_sumber=sumber_total,
                    pesan=f"{type(e).__name__}: {e}")
