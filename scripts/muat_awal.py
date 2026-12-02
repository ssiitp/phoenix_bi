"""Opsional: memuat file ekspor dari baris perintah (ETL yang sama dengan menu Manajemen Data).
Contoh: python scripts/muat_awal.py data/sales2024.xlsx data/sales2025.xlsx"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from analysis.run_all import jalankan_analisis  # noqa: E402
from database.db import get_engine, init_schema  # noqa: E402
from etl.loader import run_etl  # noqa: E402
from etl.reader import read_file, validate  # noqa: E402

if __name__ == "__main__":
    e = get_engine()
    init_schema(e)
    for f in sys.argv[1:]:
        raw = read_file(f)
        lolos, pesan = validate(raw)
        if not lolos:
            print(f, "DITOLAK:", pesan)
            continue
        r = run_etl(e, raw, Path(f).name)
        print(f"{Path(f).name}: {r['status']} | sumber {r['baris_sumber']} | dimuat {r.get('baris_dimuat')} | "
              f"selisih {r.get('selisih_baris')} baris / Rp{r.get('selisih_nilai')}")
    print(jalankan_analisis(e))
