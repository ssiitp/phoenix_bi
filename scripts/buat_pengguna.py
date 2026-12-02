"""Membuat akun atau mengganti kata sandi akun yang sudah ada. Jalankan dari folder proyek:
    python scripts/buat_pengguna.py
Akun pertama sebaiknya superadmin; superadmin dapat menambah akun lain dari menu Kelola pengguna."""
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from auth.auth import LABEL_PERAN, ada_superadmin, ambil_pengguna, create_user  # noqa: E402
from database.db import get_engine, init_schema, migrasi_pengguna  # noqa: E402

if __name__ == "__main__":
    e = get_engine()
    init_schema(e)
    migrasi_pengguna(e)
    u = input("Username: ").strip()
    lama = ambil_pengguna(e, username=u)
    bawaan = lama["peran"] if lama else ("pengguna" if ada_superadmin(e) else "superadmin")
    jawab = input(f"Peran [superadmin/pengguna] (Enter = {bawaan}): ").strip().lower() or bawaan
    if jawab not in LABEL_PERAN:
        sys.exit("Peran harus 'superadmin' atau 'pengguna'.")
    p = getpass.getpass("Password (min. 8 karakter): ")
    if p != getpass.getpass("Ulangi password: "):
        sys.exit("Password tidak sama.")
    try:
        create_user(e, u, p, peran=jawab)
    except ValueError as err:
        sys.exit(str(err))
    status = "diperbarui" if lama else "dibuat"
    print(f"Akun '{u}' {status} sebagai {LABEL_PERAN[jawab]} (password disimpan sebagai hash bcrypt).")
