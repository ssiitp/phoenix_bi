"""Safety stock, reorder point, stok target, jumlah pesan (Persamaan 2.12–2.17)."""
import math

import config


def nilai_z(tingkat_layanan: float) -> float:
    return config.NILAI_Z[round(float(tingkat_layanan), 2)]


def hitung_persediaan(ramalan_bulanan: float, hari_bulan: int, sigma_galat: float, lead_time: int,
                      tingkat_layanan: float = config.TINGKAT_LAYANAN_DEFAULT,
                      periode_tinjau: int = config.PERIODE_TINJAU, stok: int | None = None) -> dict:
    z = nilai_z(tingkat_layanan)
    d = ramalan_bulanan / hari_bulan                                 # (2.12)
    sigma_l = sigma_galat * math.sqrt(lead_time / 30)                # (2.14)
    ss_raw = z * sigma_l                                             # (2.13)
    rop_raw = d * lead_time + ss_raw                                 # (2.15)
    st_raw = d * (periode_tinjau + lead_time) + ss_raw               # (2.16)
    ss, rop, st = (math.ceil(round(x, 9)) for x in (ss_raw, rop_raw, st_raw))
    if stok is None:
        status, q = "Parameter belum lengkap", None
    elif stok <= rop:
        status, q = "Pesan", max(0, st - int(stok))                  # (2.17)
    else:
        status, q = "Aman", 0
    return dict(nilai_z=z, d_harian=d, sigma_l=sigma_l, ss_raw=ss_raw, rop_raw=rop_raw, st_raw=st_raw,
                safety_stock=ss, reorder_point=rop, stok_target=st, jumlah_pesan=q, status=status)
