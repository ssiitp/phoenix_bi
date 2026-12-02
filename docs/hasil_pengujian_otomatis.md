# Hasil pengujian otomatis (pytest)

Lingkungan: Python 3.13.2, Streamlit 1.67.0, PostgreSQL 18.4, data asli `sales2024.xlsx`, `sales2025.xlsx`,
`sales2026(12Nov2026).xlsx`.

## Status run terakhir — 2 Desember 2026

| Kelompok tes | Jumlah | Butuh basis data uji | Hasil 2 Des 2026 |
|---|---|---|---|
| `test_rumus.py` (rumus Bab II–III) | 11 | Tidak | **11 passed** |
| `test_zz_app.py::test_bb05_validasi_kolom` | 1 | Tidak | **passed** |
| `test_pengguna.py` bagian tanpa basis data | 13 | Tidak | **13 passed** |
| `test_etl.py` (BB07–BB09, hasil analisis) | 1 | Ya | belum dijalankan* |
| `test_zz_app.py` lainnya (BB01–BB03, BB06, BB10–BB16, Tren produk) | 6 | Ya | belum dijalankan* |
| `test_pengguna.py` bagian dengan basis data | 14 | Ya | belum dijalankan* |
| **Total** | **46** | | **25 passed, 21 skipped** |

\*Dilewati karena `TEST_DATABASE_URL` belum diatur: akun basis data aplikasi tidak memiliki izin
`CREATE DATABASE`. Run penuh terakhir (16 November 2026, sebelum tes manajemen pengguna ditambahkan):
**18 passed**.

Cara menjalankan run penuh:

1. Sebagai superuser PostgreSQL (mis. lewat DBeaver/pgAdmin):
   `CREATE DATABASE phoenix_bi_test OWNER phoenix;`
2. Isi `TEST_DATABASE_URL` di environment (lihat `.env.example`; basis data ini akan dikosongkan oleh tes).
3. Jalankan `pytest -v`, lalu salin jumlah passed ke tabel di atas dan ke Subbab 4.2 skripsi.

## Skenario Black Box (Tabel 3.12 / Tabel 4.3)

| ID | Skenario | Tes | Hasil yang diharapkan (diperiksa tes) |
|---|---|---|---|
| BB01 | Login benar | test_bb01_bb02_bb03_login | Masuk ke halaman Ringkasan |
| BB02 | Password salah | test_bb01_bb02_bb03_login | Pesan "Username atau password salah." |
| BB03 | Buka dashboard tanpa login | test_bb01_bb02_bb03_login | Halaman login yang tampil |
| BB04 | Unggah sales2025.xlsx | uji manual di peramban | Profil 1.433 baris, 1.320 pesanan, 01/01–31/12/2025 |
| BB05 | File tanpa kolom wajib | test_bb05_validasi_kolom | Validasi GAGAL, menyebut kolom yang hilang |
| BB06 | Pindah halaman tanpa tombol | test_bb06_rerun_tidak_menjalankan_etl | Jumlah etl_batch tetap |
| BB07 | ETL 3 file | test_etl_rekonsiliasi_ulang_rollback_dan_analisis | 2.675 baris, Rp733.548.894, selisih 0; log: sumber = dimuat + ditolak (ditolak Rp0) |
| BB08 | Unggah ulang sales2025.xlsx | test_etl_… | 1.320 pesanan diganti; total baris tetap 2.675 |
| BB09 | Galat saat muat | test_etl_… (`_uji_gagal`) | Rollback, data tetap 2.675 baris, log GAGAL |
| BB10 | Filter TikTok Shop (Feb 2024–Jul 2026) | test_bb10_bb11_kpi_dan_filter | GMV Rp131.022.574; 575 pesanan |
| BB11 | GMV Feb 2024–Jul 2026 | test_bb10_bb11_kpi_dan_filter | Rp643.621.934; 2.580 unit |
| BB12 | Analisis Produk | test_bb12_bb13_bb14_bb15_halaman_analisis | Kelas A 8, B 8, C 8 SKU |
| BB13 | SKU 100113 | test_bb12_… | MAE uji MA 8,083; SES 6,207; SES terpilih |
| BB14 | Riwayat < 12 bulan | test_bb12_… | 3 SKU "Data belum cukup" (5 SKU diramal) |
| BB15 | Stok belum diisi | test_bb12_… | 5 SKU "Parameter belum lengkap" |
| BB16 | Stok 20 untuk 100113 | test_bb16_parameter_stok | SS 13, ROP 35, ST 56, Q 36, status Pesan |
| BB17 | Ubah brand/eksklusif | uji manual di menu Pemetaan produk | Filter brand dan label eksklusif berubah |

Pemeriksaan tambahan 2 Desember 2026 pada basis data utama (hanya membaca; angka stok diganti di memori,
bukan di basis data): halaman Ringkasan dengan periode bawaan menampilkan GMV Rp643.621.934 dan 2.580 unit
(BB11); SKU 100113 dengan stok 20 menampilkan SS 13, ROP 35, ST 56, Q 36, MAE SES 6,207 vs MA 8,083, MAPE
32,76% (BB13, BB16); Pareto 8/8/8 SKU dan 5 SKU diramal (BB12, BB14).

Unit test rumus (`test_rumus.py`, 11 tes) mencocokkan angka contoh Bab III: Tabel 3.9 (MAE latih 5,972 /
5,527), Tabel 3.10 (F, MAE 8,083 / 6,207, MAPE 41,88% / 32,76%), Subbab 3.9.3 (SS 13, ROP 35, ST 56, Q 36),
sensitivitas ROP, aturan Pareto pelintas batas, KPI, dan bulan lengkap terakhir.
