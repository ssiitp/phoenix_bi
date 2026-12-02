"""Dashboard BI Phoenix Gaming Store ID — titik masuk aplikasi.
Jalankan: streamlit run app.py"""
import streamlit as st

from auth.auth import LABEL_PERAN, ambil_pengguna, check_login, user_count
from components.ui import ASET, gaya_global, gaya_login, kepala_login
from database.db import get_engine, init_schema, migrasi_pengguna, migrasi_skema

st.set_page_config(page_title="Phoenix BI", page_icon=str(ASET / "ikon.svg"), layout="wide")
gaya_global()

try:
    engine = get_engine()
    init_schema(engine)
    migrasi_pengguna(engine)
    migrasi_skema(engine)
except Exception as e:  # konfigurasi basis data belum benar
    st.error(f"Tidak dapat terhubung ke basis data: {e}")
    st.stop()


def halaman_login():
    gaya_login()
    st.image(str(ASET / "logo_phoenix.png"), width=210, alt="Phoenix Gaming Store")
    st.space("medium")
    _, tengah, _ = st.columns([1.2, 1, 1.2])
    with tengah, st.container(border=True, key="kartu_login"):
        kepala_login("Masuk ke dashboard", "Pantau penjualan, analisis produk, dan rekomendasi stok toko "
                                           "dalam satu tempat.")
        if user_count(engine) == 0:
            st.warning("Belum ada akun. Buat akun superadmin pertama dengan perintah:\n\n"
                       "`python scripts/buat_pengguna.py`")
        with st.form("login", border=False):
            u = st.text_input("Username", placeholder="Username", icon=":material/person:",
                              label_visibility="collapsed")
            p = st.text_input("Password", type="password", placeholder="Kata sandi", icon=":material/lock:",
                              label_visibility="collapsed")
            st.caption("Lupa kata sandi? Hubungi admin.", text_alignment="right")
            masuk = st.form_submit_button("Masuk", type="primary", width="stretch", key="tombol_masuk")
        if masuk:
            akun = check_login(engine, u, p) if u and p else None
            if akun:
                st.session_state.update(pengguna=akun["username"], pengguna_id=akun["pengguna_id"],
                                        peran=akun["peran"])
                st.rerun()
            else:
                st.error("Username atau password salah.")
        st.html('<div class="login-pemisah">Phoenix Gaming Store ID · Business Intelligence</div>')


if not st.session_state.get("pengguna"):
    halaman_login()
    st.stop()

# muat ulang akun dari basis data setiap kali halaman dijalankan: perubahan username/peran langsung berlaku,
# dan sesi akun yang sudah dihapus otomatis keluar
akun = ambil_pengguna(engine, pengguna_id=st.session_state.get("pengguna_id"),
                      username=st.session_state["pengguna"])
if akun is None:
    st.session_state.clear()
    st.rerun()
st.session_state.update(pengguna=akun["username"], pengguna_id=akun["pengguna_id"], peran=akun["peran"])
superadmin = akun["peran"] == "superadmin"

st.logo(str(ASET / "logo.svg"), icon_image=str(ASET / "ikon.svg"), size="large")
menu = {
    "Utama": [
        st.Page("views/ringkasan.py", title="Ringkasan", icon=":material/space_dashboard:", default=True),
        st.Page("views/tren.py", title="Tren penjualan", icon=":material/monitoring:"),
        st.Page("views/tren_produk.py", title="Tren produk", icon=":material/leaderboard:"),
    ],
    "Analisis": [
        st.Page("views/analisis_produk.py", title="Analisis produk", icon=":material/stacked_bar_chart:"),
        st.Page("views/platform.py", title="Platform & pengiriman", icon=":material/local_shipping:"),
        st.Page("views/prediksi.py", title="Prediksi & rekomendasi", icon=":material/insights:"),
    ],
}
if superadmin:  # Manajemen data dapat mengubah isi basis data, jadi khusus superadmin
    menu["Data"] = [st.Page("views/manajemen_data.py", title="Manajemen data", icon=":material/database:")]
menu["Akun"] = [st.Page("views/akun.py", title="Akun saya", icon=":material/manage_accounts:")]
if superadmin:
    menu["Akun"].append(st.Page("views/kelola_pengguna.py", title="Kelola pengguna", icon=":material/group:"))
halaman = st.navigation(menu)
with st.sidebar:
    with st.container(key="profil", border=True, horizontal=True, vertical_alignment="center", gap="small"):
        nama = akun["username"].replace("\\", "\\\\").replace("_", "\\_").replace("*", "\\*")
        st.markdown(f":small[Masuk sebagai:]  \n**:material/account_circle: {nama}** "
                    f":small[({LABEL_PERAN.get(akun['peran'], akun['peran'])})]", width="stretch")
        if st.button("Keluar", icon=":material/logout:", type="tertiary", help="Keluar dari aplikasi"):
            st.session_state.clear()
            st.rerun()
halaman.run()
