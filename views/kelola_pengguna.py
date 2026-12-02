import pandas as pd
import streamlit as st

from auth.auth import LABEL_PERAN, ambil_pengguna, daftar_pengguna, hapus_pengguna, reset_password, tambah_pengguna, \
    ubah_peran
from components.ui import kartu
from database.db import get_engine

engine = get_engine()
st.title("Kelola pengguna")

# pengecekan ulang langsung ke basis data (selain menu yang hanya muncul untuk superadmin)
saya = ambil_pengguna(engine, pengguna_id=st.session_state.get("pengguna_id"))
if saya is None or saya["peran"] != "superadmin":
    st.error("Halaman ini hanya untuk superadmin.")
    st.stop()

st.caption("Buat akun baru, atur peran, reset kata sandi, atau hapus akun. Kata sandi selalu disimpan dalam bentuk "
           "acak (hash) dan tidak pernah ditampilkan.")
PILIHAN_PERAN = ["pengguna", "superadmin"]

if pesan := st.session_state.pop("_pesan_kelola", None):
    st.success(pesan)

# ---------------------------------------------------------------- tambah pengguna baru
with kartu("tambah"):
    st.subheader("Tambah pengguna baru", anchor=False)
    with st.form("form_tambah", border=False, clear_on_submit=True):
        k1, k2 = st.columns(2)
        u = k1.text_input("Username", help="3–30 karakter: huruf, angka, titik (.), garis bawah (_), atau tanda "
                                           "hubung (-), tanpa spasi.")
        peran = k2.radio("Peran", PILIHAN_PERAN, format_func=LABEL_PERAN.get, horizontal=True,
                         help="Superadmin dapat membuka Manajemen data dan Kelola pengguna. Pengguna hanya melihat "
                              "dashboard.")
        k3, k4 = st.columns(2)
        p1 = k3.text_input("Kata sandi", type="password", help="Minimal 8 karakter.")
        p2 = k4.text_input("Ulangi kata sandi", type="password")
        buat = st.form_submit_button("Buat akun", type="primary", icon=":material/person_add:")
    if buat:
        if p1 != p2:
            st.error("Kata sandi dan ulangannya tidak sama.")
        else:
            try:
                baru = tambah_pengguna(engine, u, p1, peran, oleh=saya["pengguna_id"])
            except ValueError as e:
                st.error(str(e))
            else:
                st.success(f"Akun '{baru['username']}' berhasil dibuat dan sudah bisa dipakai login.")

# ---------------------------------------------------------------- daftar pengguna
akun = daftar_pengguna(engine)
with kartu("daftar"):
    st.subheader("Daftar pengguna", anchor=False)
    t = pd.DataFrame(akun)
    t["Username"] = [r["username"] + (" (Anda)" if r["pengguna_id"] == saya["pengguna_id"] else "") for r in akun]
    t["Peran"] = t["peran"].map(LABEL_PERAN)
    st.dataframe(t[["Username", "Peran", "dibuat_pada", "diubah_pada"]].rename(
        columns={"dibuat_pada": "Dibuat", "diubah_pada": "Terakhir diubah"}), hide_index=True, width="stretch",
        column_config={"Dibuat": st.column_config.DatetimeColumn(format="DD/MM/YYYY HH:mm"),
                       "Terakhir diubah": st.column_config.DatetimeColumn(format="DD/MM/YYYY HH:mm")})

# ---------------------------------------------------------------- ubah pengguna
with kartu("ubah"):
    st.subheader("Ubah pengguna", anchor=False)
    label = {r["pengguna_id"]: f"{r['username']} — {LABEL_PERAN[r['peran']]}"
             + (" (Anda)" if r["pengguna_id"] == saya["pengguna_id"] else "") for r in akun}
    pid = st.selectbox("Pilih akun", list(label), format_func=label.get, key="pilih_akun")
    target = next(r for r in akun if r["pengguna_id"] == pid)
    diri_sendiri = pid == saya["pengguna_id"]


    def jalankan(aksi, pesan_sukses):
        try:
            aksi()
        except ValueError as e:
            st.error(str(e))
        else:
            st.session_state["_pesan_kelola"] = pesan_sukses
            st.rerun()


    kol_reset, kol_peran, kol_hapus = st.columns(3)
    with kol_reset, st.container(border=True, height="stretch"):
        st.markdown("**:material/lock_reset: Reset kata sandi**")
        with st.form("form_reset", border=False, clear_on_submit=True):
            r1 = st.text_input("Kata sandi baru", type="password", help="Minimal 8 karakter.")
            r2 = st.text_input("Ulangi kata sandi baru", type="password")
            reset = st.form_submit_button("Reset")
        if reset:
            if r1 != r2:
                st.error("Kata sandi baru dan ulangannya tidak sama.")
            else:
                jalankan(lambda: reset_password(engine, pid, r1, oleh=saya["pengguna_id"]),
                         f"Kata sandi akun '{target['username']}' berhasil direset.")

    with kol_peran, st.container(border=True, height="stretch"):
        st.markdown("**:material/badge: Ubah peran**")
        peran_baru = st.radio("Peran", PILIHAN_PERAN, index=PILIHAN_PERAN.index(target["peran"]),
                              format_func=LABEL_PERAN.get, key=f"peran_{pid}")
        if st.button("Simpan", key="simpan_peran"):
            jalankan(lambda: ubah_peran(engine, pid, peran_baru, oleh=saya["pengguna_id"]),
                     f"Peran akun '{target['username']}' diubah menjadi {LABEL_PERAN[peran_baru]}.")

    with kol_hapus, st.container(border=True, height="stretch"):
        st.markdown("**:material/delete: Hapus akun**")
        if diri_sendiri:
            st.caption("Akun yang sedang Anda pakai tidak dapat dihapus dari sini.")
        else:
            yakin = st.checkbox("Saya yakin ingin menghapus akun ini", key=f"yakin_{pid}")
            if st.button("Hapus", type="primary", disabled=not yakin, key="hapus_akun"):
                jalankan(lambda: hapus_pengguna(engine, pid, oleh=saya["pengguna_id"]),
                         f"Akun '{target['username']}' berhasil dihapus.")
