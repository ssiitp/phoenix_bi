import pandas as pd
import streamlit as st

from auth.auth import LABEL_PERAN, ambil_pengguna, ganti_password, ganti_username
from components.ui import kartu
from database.db import get_engine

engine = get_engine()
st.title("Akun saya")
st.caption("Lihat informasi akun Anda, lalu ganti username atau kata sandi bila perlu.")

# pesan sukses dari aksi sebelumnya (halaman dimuat ulang agar nama di sidebar ikut berubah)
if pesan := st.session_state.pop("_pesan_akun", None):
    st.success(pesan)

akun = ambil_pengguna(engine, pengguna_id=st.session_state["pengguna_id"])
if akun is None:
    st.error("Akun tidak ditemukan. Silakan keluar lalu masuk kembali.")
    st.stop()

with kartu("info_akun"):
    k1, k2, k3 = st.columns(3)
    k1.metric("Username", akun["username"])
    k2.metric("Peran", LABEL_PERAN.get(akun["peran"], akun["peran"]),
              help="Superadmin dapat mengelola data dan akun pengguna lain. Pengguna hanya dapat melihat dashboard "
                   "dan mengubah akunnya sendiri.")
    k3.metric("Dibuat", f"{pd.Timestamp(akun['dibuat_pada']):%d/%m/%Y}")

kiri, kanan = st.columns(2)
with kiri, kartu("ganti_username", height="stretch"):
    st.subheader("Ganti username", anchor=False)
    with st.form("form_username", border=False):
        baru = st.text_input("Username baru", placeholder=akun["username"],
                             help="3–30 karakter: huruf, angka, titik (.), garis bawah (_), atau tanda hubung (-), "
                                  "tanpa spasi.")
        sandi = st.text_input("Kata sandi sekarang", type="password", help="Untuk memastikan ini memang Anda.")
        kirim_u = st.form_submit_button("Simpan username", type="primary", icon=":material/save:")
    if kirim_u:
        try:
            nama = ganti_username(engine, akun["pengguna_id"], baru, sandi)
        except ValueError as e:
            st.error(str(e))
        else:
            st.session_state["pengguna"] = nama
            st.session_state["_pesan_akun"] = "Username berhasil diubah."
            st.rerun()

with kanan, kartu("ganti_password", height="stretch"):
    st.subheader("Ganti kata sandi", anchor=False)
    with st.form("form_password", border=False, clear_on_submit=True):
        lama = st.text_input("Kata sandi lama", type="password")
        sandi_baru = st.text_input("Kata sandi baru", type="password", help="Minimal 8 karakter.")
        ulang = st.text_input("Ulangi kata sandi baru", type="password")
        kirim_p = st.form_submit_button("Simpan kata sandi", type="primary", icon=":material/lock_reset:")
    if kirim_p:
        if sandi_baru != ulang:
            st.error("Kata sandi baru dan ulangannya tidak sama.")
        else:
            try:
                ganti_password(engine, akun["pengguna_id"], lama, sandi_baru)
            except ValueError as e:
                st.error(str(e))
            else:
                st.success("Kata sandi berhasil diubah. Pakai kata sandi baru saat masuk berikutnya.")
