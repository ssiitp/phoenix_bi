"""Pemetaan bawaan: jasa kirim -> ekspedisi/layanan, nama produk -> brand/kategori.
Brand, kategori, dan penanda eksklusif dapat diubah pemilik di menu Manajemen Data."""
import re

EKSPEDISI = [  # (pola, nama ekspedisi) — urutan penting
    (r"^SPX", "SPX Express"), (r"^IDX|^ID Express", "ID Express"), (r"^J&T", "J&T Express"),
    (r"^Anteraja", "Anteraja"), (r"^JNE", "JNE"), (r"^SiCepat", "SiCepat"),
    (r"^GoSend|^Gojek", "GoSend"), (r"^Grab", "GrabExpress"),
]
LAYANAN = [
    (r"Trucking|JTR", "Kargo"), (r"Same ?Day|Sameday", "Same Day"), (r"Instant", "Instan"),
    (r"Hemat|Economy|Halu", "Ekonomi"), (r"YES|BEST", "Ekspres"),
    (r"Standard|Reguler|REG|Express$|-MP$|^IDX$", "Reguler"),
]


def map_jasa_kirim(nama: str) -> tuple[str, str]:
    if not nama or nama in ("--", "Tidak diketahui"):
        return "Tidak diketahui", "Tidak diketahui"
    inti = re.sub(r"^(Shopee|TikTok)-ID-", "", nama.strip())
    eksp = next((n for p, n in EKSPEDISI if re.search(p, inti, re.I)), "Lainnya")
    lay = next((n for p, n in LAYANAN if re.search(p, inti, re.I)), "Tidak dirinci")
    return eksp, lay


BRAND = ["Attack Shark", "Gravastar", "EasySMX", "Ajazz", "Leobog", "Aula", "Weikav", "Royal Kludge",
         "Rapoo", "Machenike", "Darmoshark", "VXE", "Akko", "MCHOSE", "Zifriend", "Womier", "Langtu", "DM"]
KATEGORI = [  # (pola pada nama produk, kategori)
    (r"bag|dust cover|cover", "Tas & Penutup Keyboard"), (r"keycap", "Keycaps"),
    (r"controller|gamepad|D10", "Controller"), (r"mouse ?pad|desk ?mat", "Mousepad"),
    (r"mouse|\bM[12]\b|M1 ?PRO|X[0-9]+ ", "Mouse"), (r"keyboard|\bX68|\bAKL|\bHE\b", "Keyboard"),
    (r"switch", "Switch"), (r"packaging|cardboard", "Kemasan"),
]


def tebak_brand(nama: str) -> str:
    n = (nama or "").lower()
    return next((b for b in BRAND if b.lower() in n), "Belum dipetakan")


def tebak_kategori(nama: str) -> str:
    return next((k for p, k in KATEGORI if re.search(p, nama or "", re.I)), "Belum dipetakan")
