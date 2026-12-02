"""Uji akun dan peran (migrasi, auth, hak akses menu).

Memakai TEST_DATABASE_URL seperti conftest.py, tetapi semua tabel dibuat di schema terpisah `uji_pengguna`
(dibuang setelah tes), sehingga schema dm_penjualan dan isinya tidak disentuh dan tes ini tidak butuh file data."""
import os
import re
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import create_engine, text

from tests.conftest import ROOT

SKEMA = "uji_pengguna"
SANDI = "rahasia123"

# definisi tabel pengguna versi lama (sebelum ada kolom peran dan diubah_pada)
TABEL_LAMA = """CREATE TABLE pengguna (
    pengguna_id    SERIAL       PRIMARY KEY,
    username       VARCHAR(30)  NOT NULL UNIQUE,
    password_hash  VARCHAR(100) NOT NULL,
    dibuat_pada    TIMESTAMP    NOT NULL DEFAULT now())"""


def _tabel_baru() -> str:
    """Definisi tabel pengguna diambil langsung dari schema.sql (instalasi baru)."""
    sql = (ROOT / "schema.sql").read_text(encoding="utf-8")
    return re.search(r"CREATE TABLE pengguna \(.*?\n\);", sql, re.S).group(0)


@pytest.fixture(scope="module")
def eng():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL belum diatur")
    admin = create_engine(url)
    with admin.begin() as c:
        c.execute(text(f"DROP SCHEMA IF EXISTS {SKEMA} CASCADE"))
        c.execute(text(f"CREATE SCHEMA {SKEMA}"))
    e = create_engine(url, connect_args={"options": f"-csearch_path={SKEMA}"})
    yield e
    e.dispose()
    with admin.begin() as c:
        c.execute(text(f"DROP SCHEMA IF EXISTS {SKEMA} CASCADE"))
    admin.dispose()


def _kosongkan(e, sql_tabel: str):
    with e.begin() as c:
        c.execute(text("DROP TABLE IF EXISTS pengguna"))
        c.execute(text(sql_tabel))


@pytest.fixture
def db(eng):
    """Tabel pengguna versi baru (schema.sql) yang kosong untuk setiap tes."""
    _kosongkan(eng, _tabel_baru())
    return eng


def _hash(e, username):
    with e.connect() as c:
        return c.execute(text("SELECT password_hash FROM pengguna WHERE username = :u"), {"u": username}).scalar()


def _id(e, username):
    with e.connect() as c:
        return c.execute(text("SELECT pengguna_id FROM pengguna WHERE username = :u"), {"u": username}).scalar()


# ---------------------------------------------------------------- 1. migrasi basis data lama
def test_migrasi_tabel_lama(eng):
    from auth.auth import check_login, hash_password
    from database.db import migrasi_pengguna
    _kosongkan(eng, TABEL_LAMA)
    with eng.begin() as c:
        c.execute(text("INSERT INTO pengguna(username, password_hash) VALUES ('pemilik', :h)"),
                  {"h": hash_password(SANDI)})
    migrasi_pengguna(eng)
    migrasi_pengguna(eng)                                   # idempoten: kedua kali tidak error
    with eng.connect() as c:
        kolom = {r[0] for r in c.execute(text("SELECT column_name FROM information_schema.columns "
                                              "WHERE table_schema = :s AND table_name = 'pengguna'"), {"s": SKEMA})}
        n_check = c.execute(text("SELECT COUNT(*) FROM pg_constraint WHERE conname = 'pengguna_peran_check' "
                                 "AND conrelid = to_regclass('pengguna')")).scalar()
    assert {"peran", "diubah_pada"} <= kolom and n_check == 1
    akun = check_login(eng, "pemilik", SANDI)
    assert akun is not None and akun["peran"] == "superadmin" and akun["username"] == "pemilik"
    with pytest.raises(Exception):                          # CHECK constraint aktif
        with eng.begin() as c:
            c.execute(text("UPDATE pengguna SET peran = 'raja'"))


def test_migrasi_tidak_mengubah_superadmin_yang_ada(db):
    from auth.auth import tambah_pengguna
    from database.db import migrasi_pengguna
    tambah_pengguna(db, "bos", SANDI, "superadmin")
    tambah_pengguna(db, "staf", SANDI, "pengguna")
    migrasi_pengguna(db)
    with db.connect() as c:
        peran = dict(c.execute(text("SELECT username, peran FROM pengguna")).all())
    assert peran == {"bos": "superadmin", "staf": "pengguna"}


# ---------------------------------------------------------------- 2–3. tambah pengguna
def test_tambah_pengguna_tersimpan_sebagai_hash_dan_bisa_login(db):
    from auth.auth import check_login, daftar_pengguna, tambah_pengguna
    akun = tambah_pengguna(db, "  kasir.01 ", SANDI)
    assert akun["username"] == "kasir.01" and akun["peran"] == "pengguna"
    h = _hash(db, "kasir.01")
    assert h != SANDI and SANDI not in h and h.startswith("$2")
    assert check_login(db, "kasir.01", SANDI) == {"pengguna_id": akun["pengguna_id"], "username": "kasir.01",
                                                  "peran": "pengguna"}
    assert check_login(db, "kasir.01", "salah12345") is None
    daftar = daftar_pengguna(db)
    assert len(daftar) == 1 and "password_hash" not in daftar[0]
    assert set(daftar[0]) == {"pengguna_id", "username", "peran", "dibuat_pada", "diubah_pada"}


def test_tambah_pengguna_username_sudah_dipakai(db):
    from auth.auth import check_login, tambah_pengguna
    tambah_pengguna(db, "kasir", SANDI)
    h = _hash(db, "kasir")
    for nama in ("kasir", "KASIR"):
        with pytest.raises(ValueError, match="Username sudah dipakai"):
            tambah_pengguna(db, nama, "sandibaru99")
    assert _hash(db, "kasir") == h and check_login(db, "kasir", SANDI)


# ---------------------------------------------------------------- 4. validasi
@pytest.mark.parametrize("u", ["", "   ", "ab", "a" * 31, "nama saya", "nama@toko", "budi!", "ñoño"])
def test_validasi_username_ditolak(u):
    from auth.auth import validasi_username
    with pytest.raises(ValueError):
        validasi_username(u)


def test_validasi_username_dan_password_diterima():
    from auth.auth import validasi_password, validasi_username
    assert validasi_username("  admin_toko-1.2 ") == "admin_toko-1.2"
    assert validasi_password("12345678") == "12345678"


@pytest.mark.parametrize("p", ["", "1234567", "a" * 73, "é" * 37])
def test_validasi_password_ditolak(p):
    from auth.auth import validasi_password
    with pytest.raises(ValueError):
        validasi_password(p)


def test_tambah_pengguna_menolak_masukan_tidak_valid(db):
    from auth.auth import tambah_pengguna, user_count
    for u, p in (("ab", SANDI), ("nama saya", SANDI), ("kasir", "pendek")):
        with pytest.raises(ValueError):
            tambah_pengguna(db, u, p)
    assert user_count(db) == 0


# ---------------------------------------------------------------- 5–6. ganti kata sandi dan username
def test_ganti_password(db):
    from auth.auth import check_login, ganti_password, tambah_pengguna
    pid = tambah_pengguna(db, "kasir", SANDI)["pengguna_id"]
    with pytest.raises(ValueError, match="lama salah"):
        ganti_password(db, pid, "bukanini99", "sandibaru99")
    with pytest.raises(ValueError, match="tidak boleh sama"):
        ganti_password(db, pid, SANDI, SANDI)
    assert check_login(db, "kasir", SANDI)
    ganti_password(db, pid, SANDI, "sandibaru99")
    assert check_login(db, "kasir", SANDI) is None and check_login(db, "kasir", "sandibaru99")


def test_ganti_username(db):
    from auth.auth import check_login, ganti_username, tambah_pengguna
    tambah_pengguna(db, "bos", SANDI, "superadmin")
    pid = tambah_pengguna(db, "kasir", SANDI)["pengguna_id"]
    with pytest.raises(ValueError, match="Username sudah dipakai"):
        ganti_username(db, pid, "bos", SANDI)
    with pytest.raises(ValueError, match="Kata sandi sekarang salah"):
        ganti_username(db, pid, "kasir2", "bukanini99")
    assert ganti_username(db, pid, " kasir2 ", SANDI) == "kasir2"
    assert check_login(db, "kasir", SANDI) is None and check_login(db, "kasir2", SANDI)["pengguna_id"] == pid


def test_diubah_pada_diperbarui(db):
    from auth.auth import ambil_pengguna, reset_password, tambah_pengguna
    pid = tambah_pengguna(db, "kasir", SANDI)["pengguna_id"]
    with db.begin() as c:
        c.execute(text("UPDATE pengguna SET diubah_pada = '2020-01-01' WHERE pengguna_id = :id"), {"id": pid})
    reset_password(db, pid, "sandibaru99")
    assert ambil_pengguna(db, pid)["diubah_pada"] > pd.Timestamp("2021-01-01")


# ---------------------------------------------------------------- 7. pengaman superadmin
def test_superadmin_terakhir_tidak_bisa_dihapus_atau_diturunkan(db):
    from auth.auth import ambil_pengguna, create_user, hapus_pengguna, tambah_pengguna, ubah_peran
    bos = tambah_pengguna(db, "bos", SANDI, "superadmin")["pengguna_id"]
    staf = tambah_pengguna(db, "staf", SANDI)["pengguna_id"]
    with pytest.raises(ValueError, match="Superadmin terakhir"):
        ubah_peran(db, bos, "pengguna")
    with pytest.raises(ValueError, match="Superadmin terakhir"):
        hapus_pengguna(db, bos, oleh=None)
    with pytest.raises(ValueError, match="Superadmin terakhir"):
        create_user(db, "bos", SANDI, peran="pengguna")
    with pytest.raises(ValueError, match="sendiri"):
        hapus_pengguna(db, bos, oleh=bos)
    with pytest.raises(ValueError, match="hanya untuk superadmin"):    # pengguna biasa tidak bisa mengelola akun
        hapus_pengguna(db, bos, oleh=staf)
    assert ambil_pengguna(db, bos)["peran"] == "superadmin"
    # setelah ada superadmin kedua, superadmin pertama boleh diturunkan
    ubah_peran(db, staf, "superadmin", oleh=bos)
    ubah_peran(db, bos, "pengguna", oleh=staf)
    hapus_pengguna(db, bos, oleh=staf)
    assert ambil_pengguna(db, bos) is None


def test_create_user_lama_tetap_berfungsi(db):
    from auth.auth import ambil_pengguna, check_login, create_user
    create_user(db, "pemilik", SANDI)                       # akun pertama -> superadmin
    create_user(db, "kedua", SANDI)                         # sudah ada superadmin -> pengguna
    create_user(db, "pemilik", "sandibaru99")               # akun lama: ganti kata sandi, peran tetap
    assert ambil_pengguna(db, username="pemilik")["peran"] == "superadmin"
    assert ambil_pengguna(db, username="kedua")["peran"] == "pengguna"
    assert check_login(db, "pemilik", "sandibaru99") and check_login(db, "pemilik", SANDI) is None


# ---------------------------------------------------------------- 8. hak akses menu (AppTest)
@pytest.fixture
def app_db(db, monkeypatch):
    """Aplikasi diarahkan ke schema uji; data penjualan dikosongkan agar tes tidak bergantung pada data asli."""
    import components.ui as ui
    import database.db as dbm
    monkeypatch.setattr(dbm, "get_engine", lambda url=None: db)
    monkeypatch.setattr(ui, "get_engine", lambda url=None: db)
    monkeypatch.setattr(ui, "data_penjualan", lambda: pd.DataFrame())
    monkeypatch.setattr(dbm, "init_schema", lambda e: False)
    return db


def _app_sebagai(username):
    from auth.auth import check_login
    from streamlit.testing.v1 import AppTest
    akun = check_login(_app_sebagai.db, username, SANDI)
    at = AppTest.from_file(str(Path(ROOT) / "app.py"), default_timeout=60)
    at.session_state["pengguna"] = akun["username"]
    at.session_state["pengguna_id"] = akun["pengguna_id"]
    at.session_state["peran"] = akun["peran"]
    at.run()
    assert not at.exception
    return at


def _buka(at, halaman):
    at.switch_page(halaman)
    at.run()
    return [t.value for t in at.title], [e.value for e in at.error], at.exception


def test_menu_pengguna_biasa(app_db):
    from auth.auth import tambah_pengguna
    tambah_pengguna(app_db, "bos", SANDI, "superadmin")
    tambah_pengguna(app_db, "staf", SANDI)
    _app_sebagai.db = app_db
    at = _app_sebagai("staf")
    assert "Masuk sebagai" in at.sidebar.markdown[0].value and "Pengguna" in at.sidebar.markdown[0].value
    # halaman yang tidak didaftarkan ke st.navigation tidak dapat dibuka sama sekali
    for halaman in ("views/kelola_pengguna.py", "views/manajemen_data.py"):
        with pytest.raises(ValueError, match="Could not find a navigation page"):
            at.switch_page(halaman)
    judul_tampil, _, exc = _buka(at, "views/akun.py")
    assert judul_tampil == ["Akun saya"] and not exc


def test_menu_superadmin(app_db):
    from auth.auth import tambah_pengguna
    tambah_pengguna(app_db, "bos", SANDI, "superadmin")
    _app_sebagai.db = app_db
    at = _app_sebagai("bos")
    assert "Superadmin" in at.sidebar.markdown[0].value
    judul, galat, exc = _buka(at, "views/kelola_pengguna.py")
    assert judul == ["Kelola pengguna"] and not galat and not exc
    judul, _, exc = _buka(at, "views/manajemen_data.py")
    assert judul == ["Manajemen data"]
    judul, _, exc = _buka(at, "views/akun.py")
    assert judul == ["Akun saya"] and not exc


def test_superadmin_membuat_akun_lalu_akun_bisa_login(app_db):
    from auth.auth import check_login, tambah_pengguna
    tambah_pengguna(app_db, "bos", SANDI, "superadmin")
    _app_sebagai.db = app_db
    at = _app_sebagai("bos")
    _buka(at, "views/kelola_pengguna.py")
    at.text_input[0].input("kasir.baru")
    at.text_input[1].input("sandiKasir1")
    at.text_input[2].input("sandiKasir1")
    at.form_submit_button[0].click()
    at.run()
    assert "Akun 'kasir.baru' berhasil dibuat dan sudah bisa dipakai login." in [s.value for s in at.success]
    assert any("kasir.baru" in str(v) for v in at.dataframe[0].value["Username"])
    assert check_login(app_db, "kasir.baru", "sandiKasir1")["peran"] == "pengguna"
    assert "sandiKasir1" not in at.dataframe[0].value.to_string()


def test_akun_saya_ganti_username(app_db):
    from auth.auth import check_login, tambah_pengguna
    tambah_pengguna(app_db, "bos", SANDI, "superadmin")
    tambah_pengguna(app_db, "staf", SANDI)
    _app_sebagai.db = app_db
    at = _app_sebagai("staf")
    _buka(at, "views/akun.py")
    at.text_input[0].input("staf.baru")
    at.text_input[1].input(SANDI)
    at.form_submit_button[0].click()
    at.run()
    assert "Username berhasil diubah." in [s.value for s in at.success]
    assert "staf.baru" in at.sidebar.markdown[0].value
    assert check_login(app_db, "staf.baru", SANDI)
