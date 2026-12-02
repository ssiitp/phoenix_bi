# Dashboard BI Phoenix Gaming Store ID

Prototipe *dashboard Business Intelligence* untuk pemantauan penjualan dan rekomendasi pengadaan
(skripsi Siti Noerfalla Turangga Putri, Sistem Informasi, Universitas Tarumanagara).

**Teknologi:** Python 3.12+, Streamlit, PostgreSQL 16, pandas, NumPy, SQLAlchemy, Plotly, bcrypt, pytest.
**Alur:** file ekspor BigSeller → unggah di aplikasi → *profiling* & validasi → tombol **Jalankan ETL** →
*data mart star schema* (PostgreSQL) → KPI, Pareto ABC, MA/SES, SS/ROP → halaman *dashboard*.

## 1. Instalasi

```bash
# 1) Buat basis data (sekali saja)
psql -U postgres -c "CREATE USER phoenix WITH PASSWORD 'GANTI_PASSWORD';"
psql -U postgres -c "CREATE DATABASE phoenix_bi OWNER phoenix;"

# 2) Lingkungan Python
python -m venv .venv
.venv\Scripts\activate          # Windows   (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt

# 3) Kredensial: salin contoh lalu isi password
copy .streamlit\secrets.toml.example .streamlit\secrets.toml     # Linux/Mac: cp ...
#    (alternatif: set environment variable DATABASE_URL, lihat .env.example)

# 4) Buat akun superadmin pertama (password disimpan sebagai hash bcrypt)
python scripts/buat_pengguna.py

# 5) Jalankan aplikasi
streamlit run app.py
```

Tabel dibuat otomatis dari `schema.sql` (schema `dm_penjualan`) saat aplikasi pertama kali dijalankan.
Untuk perintah `scripts/...` dan `pytest`, set `DATABASE_URL` sebagai environment variable
(skrip baris perintah tidak membaca `secrets.toml` di luar Streamlit).

## 2. Cara pakai (pemilik)

1. **Login** dengan akun yang dibuat di langkah 4 (lihat juga bagian *Akun dan peran*).
2. **Manajemen Data → Unggah & ETL**: unggah satu atau beberapa file ekspor pesanan BigSeller (.xlsx).
   Periksa hasil *profiling* (baris, pesanan, rentang tanggal, status, toko lain, SKU baru).
   Tekan **Jalankan ETL**. Laporan rekonsiliasi harus menunjukkan selisih 0 baris dan Rp0.
   Unggah ulang file yang sama atau file yang tumpang-tindih tidak menggandakan data
   (baris pesanan yang sama diganti).
3. **Parameter persediaan**: unduh templat, isi `stok_saat_ini`, `lead_time_hari`, `tingkat_layanan`
   (0,90/0,95/0,99), lalu unggah. Tanpa stok, status rekomendasi = *Parameter belum lengkap*.
4. **Pemetaan produk**: perbaiki brand, kategori, dan tandai produk **eksklusif**.
5. Lihat halaman **Ringkasan, Tren Penjualan, Tren Produk, Analisis Produk, Platform & Pengiriman, Prediksi & Rekomendasi**.

### Akun dan peran

Ada dua peran: **superadmin** dan **pengguna**.

| Menu | Superadmin | Pengguna |
|---|---|---|
| Ringkasan, Tren penjualan, Tren produk, Analisis produk, Platform & pengiriman, Prediksi & rekomendasi | ✔ | ✔ |
| Manajemen data (unggah, ETL, parameter, pemetaan) | ✔ | ✘ |
| Akun saya (ganti username dan kata sandi sendiri) | ✔ | ✔ |
| Kelola pengguna (tambah, reset kata sandi, ubah peran, hapus akun) | ✔ | ✘ |

- **Superadmin pertama**: jalankan `python scripts/buat_pengguna.py`, isi username, lalu tekan Enter pada
  pertanyaan peran (bawaannya *superadmin* jika belum ada superadmin), lalu isi password dua kali.
  Skrip yang sama juga dapat dipakai untuk mengganti password akun yang lupa.
- **Menambah pengguna dari dashboard**: login sebagai superadmin → menu **Kelola pengguna** → isi username,
  kata sandi (2×), dan peran → **Buat akun**. Akun langsung bisa dipakai login.
- Username 3–30 karakter (huruf, angka, `.`, `_`, `-`, tanpa spasi); kata sandi minimal 8 karakter dan selalu
  disimpan sebagai hash bcrypt.
- Superadmin terakhir tidak dapat dihapus atau diturunkan perannya, dan akun sendiri tidak dapat dihapus dari
  halaman Kelola pengguna.
- **Basis data lama** (dibuat sebelum ada peran) dimigrasikan otomatis saat aplikasi dijalankan: kolom `peran` dan
  `diubah_pada` ditambahkan tanpa menghapus data, dan jika belum ada superadmin, semua akun yang ada dijadikan
  superadmin.

## 3. Struktur kode

| Folder/berkas | Isi |
|---|---|
| `app.py` | Titik masuk: koneksi, login, navigasi |
| `config.py` | Parameter metodologi (batas ABC, n, α, lead time, Z) dan pembacaan kredensial |
| `auth/` | Hash & verifikasi bcrypt, login, peran, tambah/ubah/hapus akun |
| `etl/` | `reader` (baca + validasi, kolom data pribadi tidak diambil), `profiling`, `mapping` (jasa kirim, brand, kategori), `transform`, `loader` (transaksi, ganti per pesanan, rekonsiliasi, log) |
| `analysis/` | `kpi`, `pareto`, `forecast` (MA, SES, MAE, MAPE, RMSE — NumPy), `inventory` (SS, ROP, ST, Q), `run_all` |
| `database/` | Engine SQLAlchemy, inisialisasi skema, kueri gabungan fakta–dimensi |
| `components/` | Format rupiah/angka, cache data, filter sidebar |
| `views/` | Halaman dashboard (dipakai `st.navigation`) |
| `scripts/` | `buat_pengguna.py`, `muat_awal.py` (ETL dari baris perintah) |
| `tests/` | *Unit test* rumus (angka Bab III), uji ETL & analisis pada data asli, uji antarmuka (Black Box) |
| `schema.sql` | Definisi *data mart* (acuan Gambar 3.9 dan 3.10) |

## 4. Pengujian

```bash
# basis data KHUSUS uji (akan dikosongkan setiap kali tes)
psql -U postgres -c "CREATE DATABASE phoenix_bi_test OWNER phoenix;"
# letakkan 3 file ekspor asli di folder data/ (atau set DATA_DIR)
set TEST_DATABASE_URL=postgresql+psycopg2://phoenix:...@localhost:5432/phoenix_bi_test   # Linux/Mac: export
pytest -v
```

Tanpa `TEST_DATABASE_URL`, hanya *unit test* rumus yang dijalankan (tes basis data dilewati).
`tests/test_pengguna.py` (akun dan peran) hanya butuh `TEST_DATABASE_URL`, tidak butuh file data; tes ini bekerja di
schema sementara `uji_pengguna` yang dihapus kembali setelah tes selesai.

## 5. Aturan penting yang diterapkan

- Penjualan valid = toko Phoenix (Shopee "Phoenix Gaming Store ID", TikTok "PHOENIX GAMING STORE") dan status ≠ Dibatalkan.
- GMV = Σ `Subtotal Produk` per item; nilai tingkat pesanan (Total Pesanan, ongkir) tidak dijumlahkan.
- Periode analisis berakhir pada **bulan lengkap terakhir** (data s.d. 11 Agustus 2026 → Juli 2026).
- Pareto: 6 bulan (Feb–Jul 2026) lengkap terakhir; kelas dari kumulatif *sebelum* SKU (A < 80%, B < 95%).
- Peramalan: SKU kelas A dengan riwayat ≥ 12 bulan; uji = 6 bulan terakhir; n ∈ {2..6}, α ∈ {0,1..0,9}
  dipilih dengan MAE latih; metode dipilih dengan MAE uji; MAPE hanya pada bulan aktual > 0.
- SS = Z × RMSE galat × √(L/30); ROP = d × L + SS; ST = d × (T + L) + SS; dibulatkan ke atas.
- ETL hanya dipicu tombol; semua langkah muat dalam satu transaksi (gagal → *rollback* + log GAGAL).
