"""Autentikasi dan pengelolaan akun (hash bcrypt, peran superadmin/pengguna).

Semua fungsi yang mengubah data melempar ValueError dengan pesan berbahasa Indonesia yang siap ditampilkan.
Kata sandi asli tidak pernah disimpan, dicetak, atau dikembalikan; hanya hash bcrypt yang masuk basis data."""
import re

import bcrypt
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

PERAN = ("superadmin", "pengguna")
LABEL_PERAN = {"superadmin": "Superadmin", "pengguna": "Pengguna"}
_POLA_USERNAME = re.compile(r"^[A-Za-z0-9._-]{3,30}$")
_KOLOM_PUBLIK = "pengguna_id, username, peran, dibuat_pada, diubah_pada"


# ---------------------------------------------------------------- hash dan validasi
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def validasi_username(u) -> str:
    """Mengembalikan username yang sudah dirapikan (spasi awal/akhir dibuang)."""
    u = (u or "").strip()
    if not u:
        raise ValueError("Username wajib diisi.")
    if not 3 <= len(u) <= 30:
        raise ValueError("Username harus 3–30 karakter.")
    if not _POLA_USERNAME.match(u):
        raise ValueError("Username hanya boleh berisi huruf, angka, titik (.), garis bawah (_), dan tanda hubung (-), "
                         "tanpa spasi.")
    return u


def validasi_password(p) -> str:
    p = p or ""
    if len(p) < 8:
        raise ValueError("Kata sandi minimal 8 karakter.")
    if len(p.encode("utf-8")) > 72:
        raise ValueError("Kata sandi terlalu panjang (maksimal 72 byte, kira-kira 72 huruf biasa).")
    return p


def validasi_peran(peran) -> str:
    if peran not in PERAN:
        raise ValueError("Peran tidak dikenal. Pilih Superadmin atau Pengguna.")
    return peran


# ---------------------------------------------------------------- bantuan internal (dalam satu transaksi)
def _baris(c, pengguna_id, kunci: bool = False):
    sql = "SELECT pengguna_id, username, password_hash, peran FROM pengguna WHERE pengguna_id = :id"
    row = c.execute(text(sql + (" FOR UPDATE" if kunci else "")), {"id": pengguna_id}).mappings().first()
    if row is None:
        raise ValueError("Akun tidak ditemukan. Mungkin sudah dihapus.")
    return row


def _username_dipakai(c, username: str, kecuali_id=None) -> bool:
    return c.execute(text("SELECT 1 FROM pengguna WHERE lower(username) = lower(:u) "
                          "AND (CAST(:id AS INTEGER) IS NULL OR pengguna_id <> :id)"),
                     {"u": username, "id": kecuali_id}).first() is not None


def _pastikan_superadmin(c, oleh) -> None:
    """Pengecekan ulang di basis data: pelaku aksi harus superadmin (jika `oleh` diberikan)."""
    if oleh is None:
        return
    row = c.execute(text("SELECT peran FROM pengguna WHERE pengguna_id = :id"), {"id": oleh}).first()
    if row is None or row[0] != "superadmin":
        raise ValueError("Aksi ini hanya untuk superadmin.")


def _jumlah_superadmin_terkunci(c) -> int:
    """Mengunci baris superadmin agar dua aksi bersamaan tidak menghabiskan superadmin terakhir."""
    return len(c.execute(text("SELECT pengguna_id FROM pengguna WHERE peran = 'superadmin' FOR UPDATE")).all())


def _ada_superadmin(c) -> bool:
    return c.execute(text("SELECT 1 FROM pengguna WHERE peran = 'superadmin' LIMIT 1")).first() is not None


# ---------------------------------------------------------------- login dan baca data
def check_login(engine, username: str, password: str) -> dict | None:
    """Mengembalikan {pengguna_id, username, peran} jika berhasil, atau None jika gagal."""
    with engine.connect() as c:
        row = c.execute(text("SELECT pengguna_id, username, peran, password_hash FROM pengguna WHERE username = :u"),
                        {"u": (username or "").strip()}).mappings().first()
    if row is None or not verify_password(password or "", row["password_hash"]):
        return None
    return {"pengguna_id": row["pengguna_id"], "username": row["username"], "peran": row["peran"]}


def ambil_pengguna(engine, pengguna_id: int | None = None, username: str | None = None) -> dict | None:
    """Data akun tanpa hash, dicari dengan id (diutamakan) atau username."""
    with engine.connect() as c:
        if pengguna_id is not None:
            row = c.execute(text(f"SELECT {_KOLOM_PUBLIK} FROM pengguna WHERE pengguna_id = :id"),
                            {"id": pengguna_id}).mappings().first()
        else:
            row = c.execute(text(f"SELECT {_KOLOM_PUBLIK} FROM pengguna WHERE username = :u"),
                            {"u": username}).mappings().first()
    return dict(row) if row else None


def daftar_pengguna(engine) -> list[dict]:
    """Semua akun (tanpa hash kata sandi), urut menurut username."""
    with engine.connect() as c:
        return [dict(r) for r in c.execute(text(f"SELECT {_KOLOM_PUBLIK} FROM pengguna ORDER BY lower(username)"))
                .mappings()]


def user_count(engine) -> int:
    with engine.connect() as c:
        return c.execute(text("SELECT COUNT(*) FROM pengguna")).scalar_one()


def ada_superadmin(engine) -> bool:
    with engine.connect() as c:
        return _ada_superadmin(c)


# ---------------------------------------------------------------- perubahan akun
def tambah_pengguna(engine, username: str, password: str, peran: str = "pengguna", oleh: int | None = None) -> dict:
    """Membuat akun baru. Menolak username yang sudah dipakai (akun lama tidak ditimpa)."""
    username, password, peran = validasi_username(username), validasi_password(password), validasi_peran(peran)
    try:
        with engine.begin() as c:
            _pastikan_superadmin(c, oleh)
            if _username_dipakai(c, username):
                raise ValueError("Username sudah dipakai.")
            row = c.execute(text(f"""INSERT INTO pengguna(username, password_hash, peran) VALUES (:u, :h, :p)
                                     RETURNING {_KOLOM_PUBLIK}"""),
                            {"u": username, "h": hash_password(password), "p": peran}).mappings().one()
    except IntegrityError:  # username dibuat bersamaan oleh proses lain
        raise ValueError("Username sudah dipakai.") from None
    return dict(row)


def ganti_username(engine, pengguna_id: int, username_baru: str, password_sekarang: str) -> str:
    username_baru = validasi_username(username_baru)
    try:
        with engine.begin() as c:
            row = _baris(c, pengguna_id, kunci=True)
            if not verify_password(password_sekarang or "", row["password_hash"]):
                raise ValueError("Kata sandi sekarang salah.")
            if username_baru == row["username"]:
                raise ValueError("Username baru sama dengan username sekarang.")
            if _username_dipakai(c, username_baru, kecuali_id=pengguna_id):
                raise ValueError("Username sudah dipakai.")
            c.execute(text("UPDATE pengguna SET username = :u, diubah_pada = now() WHERE pengguna_id = :id"),
                      {"u": username_baru, "id": pengguna_id})
    except IntegrityError:
        raise ValueError("Username sudah dipakai.") from None
    return username_baru


def ganti_password(engine, pengguna_id: int, password_lama: str, password_baru: str) -> None:
    password_baru = validasi_password(password_baru)
    with engine.begin() as c:
        row = _baris(c, pengguna_id, kunci=True)
        if not verify_password(password_lama or "", row["password_hash"]):
            raise ValueError("Kata sandi lama salah.")
        if verify_password(password_baru, row["password_hash"]):
            raise ValueError("Kata sandi baru tidak boleh sama dengan kata sandi lama.")
        c.execute(text("UPDATE pengguna SET password_hash = :h, diubah_pada = now() WHERE pengguna_id = :id"),
                  {"h": hash_password(password_baru), "id": pengguna_id})


def reset_password(engine, pengguna_id: int, password_baru: str, oleh: int | None = None) -> None:
    """Khusus superadmin: mengganti kata sandi akun lain tanpa kata sandi lama."""
    password_baru = validasi_password(password_baru)
    with engine.begin() as c:
        _pastikan_superadmin(c, oleh)
        _baris(c, pengguna_id, kunci=True)
        c.execute(text("UPDATE pengguna SET password_hash = :h, diubah_pada = now() WHERE pengguna_id = :id"),
                  {"h": hash_password(password_baru), "id": pengguna_id})


def ubah_peran(engine, pengguna_id: int, peran: str, oleh: int | None = None) -> None:
    peran = validasi_peran(peran)
    with engine.begin() as c:
        _pastikan_superadmin(c, oleh)
        jumlah_sa = _jumlah_superadmin_terkunci(c)
        row = _baris(c, pengguna_id, kunci=True)
        if row["peran"] == peran:
            raise ValueError(f"Akun ini sudah berperan {LABEL_PERAN[peran]}.")
        if row["peran"] == "superadmin" and jumlah_sa <= 1:
            raise ValueError("Superadmin terakhir tidak boleh diturunkan perannya. Jadikan akun lain superadmin "
                             "terlebih dahulu.")
        c.execute(text("UPDATE pengguna SET peran = :p, diubah_pada = now() WHERE pengguna_id = :id"),
                  {"p": peran, "id": pengguna_id})


def hapus_pengguna(engine, pengguna_id: int, oleh: int | None = None) -> None:
    """`oleh` = id akun yang melakukan penghapusan; akun sendiri tidak boleh dihapus."""
    with engine.begin() as c:
        if oleh is not None and int(oleh) == int(pengguna_id):
            raise ValueError("Anda tidak dapat menghapus akun Anda sendiri.")
        _pastikan_superadmin(c, oleh)
        jumlah_sa = _jumlah_superadmin_terkunci(c)
        row = _baris(c, pengguna_id, kunci=True)
        if row["peran"] == "superadmin" and jumlah_sa <= 1:
            raise ValueError("Superadmin terakhir tidak boleh dihapus.")
        c.execute(text("DELETE FROM pengguna WHERE pengguna_id = :id"), {"id": pengguna_id})


def create_user(engine, username: str, password: str, peran: str | None = None) -> None:
    """Fungsi lama (dipakai scripts/buat_pengguna.py dan tes): membuat akun atau mengganti kata sandinya.
    peran=None: akun baru menjadi superadmin jika belum ada superadmin, selain itu pengguna; peran akun lama tetap."""
    username = (username or "").strip()
    if not username:
        raise ValueError("Username wajib diisi.")
    password = validasi_password(password)
    if peran is not None:
        validasi_peran(peran)
    with engine.begin() as c:
        lama = c.execute(text("SELECT peran FROM pengguna WHERE username = :u FOR UPDATE"), {"u": username}).first()
        if lama and lama[0] == "superadmin" and peran == "pengguna" and _jumlah_superadmin_terkunci(c) <= 1:
            raise ValueError("Superadmin terakhir tidak boleh diturunkan perannya.")
        peran_baru = peran or ("pengguna" if _ada_superadmin(c) else "superadmin")
        c.execute(text("""INSERT INTO pengguna(username, password_hash, peran) VALUES (:u, :h, :p)
                          ON CONFLICT (username) DO UPDATE
                          SET password_hash = EXCLUDED.password_hash,
                              peran = COALESCE(CAST(:pe AS VARCHAR), pengguna.peran),
                              diubah_pada = now()"""),
                  {"u": username, "h": hash_password(password), "p": peran_baru, "pe": peran})
