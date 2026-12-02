import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
DATA_DIR = Path(os.getenv("DATA_DIR", ROOT / "data"))
FILES = ["sales2024.xlsx", "sales2025.xlsx", "sales2026(12Nov2026).xlsx"]


@pytest.fixture(scope="session")
def engine_uji():
    """Basis data uji kosong. Isi TEST_DATABASE_URL, mis. postgresql+psycopg2://postgres@localhost/phoenix_bi_test"""
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL belum diatur")
    if not all((DATA_DIR / f).exists() for f in FILES):
        pytest.skip(f"File data asli tidak ditemukan di {DATA_DIR}")
    from sqlalchemy import create_engine, text
    from database.db import init_schema
    e = create_engine(url, connect_args={"options": "-csearch_path=dm_penjualan"})
    with e.begin() as c:
        c.execute(text("DROP SCHEMA IF EXISTS dm_penjualan CASCADE"))
    init_schema(e)
    return e
