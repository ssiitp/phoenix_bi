"""Komponen tampilan bersama: format angka, data ter-cache, filter sidebar, gaya tampilan."""
import base64
import html
import re
from functools import lru_cache
from pathlib import Path

import pandas as pd
import streamlit as st

from database.db import get_engine, load_penjualan, query

NAVY, ORANYE, ABU, GARIS = "#18213A", "#F06A2A", "#EEF1F8", "#C9D0DE"
WARNA = {"Shopee": ORANYE, "TikTok Shop": NAVY, "A": NAVY, "B": ORANYE, "C": GARIS,
         "utama": NAVY, "kedua": ORANYE, "ketiga": "#7C8BA6", "netral": "#9AA3B8", "teks": NAVY}
TAHUN_WARNA = ["#C9D0DE", "#8C97B0", NAVY, ORANYE]
ASET = Path(__file__).resolve().parent.parent / "assets"

# Gaya "editorial": navy + oranye, sudut tegas, garis atas tebal, label huruf kapital, angka besar.
_CSS = """
<style>
/* judul halaman */
h1 { letter-spacing: -.02em; }

/* kartu putih bergaris atas navy untuk grafik dan tabel */
[class*="st-key-kartu"] {
  background: #FFFFFF;
  border: 1px solid #DDE2EC !important;
  border-top: 3px solid #18213A !important;
  border-radius: 3px !important;
  box-shadow: none;
}
[class*="st-key-kartu"] h3 { font-weight: 800; }

/* kartu angka (KPI): tanpa kotak, hanya garis atas tebal seperti laporan cetak */
[class*="st-key-kartu_kpi"] {
  background: transparent;
  border: none !important;
  border-top: 3px solid #18213A !important;
  border-radius: 0 !important;
  padding: .7rem .1rem .2rem !important;
}
[class*="st-key-kartu_kpi"] [data-testid="stMetricLabel"] p {
  text-transform: uppercase; font-size: .7rem; font-weight: 800; letter-spacing: .12em; color: #18213A;
}
[class*="st-key-kartu_kpi"] [data-testid="stMetricValue"] { color: #F06A2A; line-height: 1.1; }

/* kartu profil di sidebar */
.st-key-profil { background: #232E4D; border: 1px solid #2E3A5C !important; border-radius: 3px !important; }
.st-key-profil p { margin: 0; }
.st-key-kartu_login { padding: .75rem .5rem; }

/* ---- elemen editorial bersama (dipakai lewat helper di bawah) ---- */
.ed { font-family: inherit; color: #18213A; }
.ed-lbl { font-size: .7rem; font-weight: 800; letter-spacing: .12em; text-transform: uppercase; }
.ed-pita { display: flex; gap: 1.2rem; padding: 1rem 1.2rem; font-size: .9rem; line-height: 1.55; }
.ed-pita .ed-lbl { flex: none; min-width: 6.5rem; padding-top: .2rem; }
.ed-pita.gelap { background: #18213A; color: #FFFFFF; }
.ed-pita.gelap .ed-lbl { color: #F08C2E; }
.ed-pita.gelap b { color: #FFFFFF; }
@media (max-width: 900px) { .ed-pita { flex-direction: column; gap: .3rem; } }
</style>
"""


def gaya_global() -> None:
    """Sisipkan CSS kartu. Warna, font, dan sidebar diatur di .streamlit/config.toml."""
    st.html(_CSS)


_CSS_LOGIN = """
<style>
/* latar langit cerah: gradasi biru, awan lembut di bawah, dan dua garis lengkung tipis */
.stApp {
  background:
    radial-gradient(circle at 4% 88%, rgba(255,255,255,.95) 0, rgba(255,255,255,.55) 5vw, rgba(255,255,255,0) 10vw),
    radial-gradient(circle at 14% 80%, rgba(255,255,255,.75) 0, rgba(255,255,255,.35) 4vw, rgba(255,255,255,0) 8vw),
    radial-gradient(circle at 24% 92%, rgba(255,255,255,.95) 0, rgba(255,255,255,.55) 6vw, rgba(255,255,255,0) 12vw),
    radial-gradient(circle at 40% 98%, rgba(255,255,255,.95) 0, rgba(255,255,255,.5) 6vw, rgba(255,255,255,0) 12vw),
    radial-gradient(circle at 58% 95%, rgba(255,255,255,.9) 0, rgba(255,255,255,.5) 6vw, rgba(255,255,255,0) 11vw),
    radial-gradient(circle at 76% 86%, rgba(255,255,255,.85) 0, rgba(255,255,255,.45) 5vw, rgba(255,255,255,0) 10vw),
    radial-gradient(circle at 88% 78%, rgba(255,255,255,.7) 0, rgba(255,255,255,.3) 4vw, rgba(255,255,255,0) 8vw),
    radial-gradient(circle at 97% 90%, rgba(255,255,255,.95) 0, rgba(255,255,255,.55) 6vw, rgba(255,255,255,0) 12vw),
    radial-gradient(circle at 8% 22%, rgba(255,255,255,.35) 0, rgba(255,255,255,0) 9vw),
    radial-gradient(circle at 90% 30%, rgba(255,255,255,.3) 0, rgba(255,255,255,0) 10vw),
    radial-gradient(ellipse 70% 14% at 50% 104%, #FFFFFF 0 45%, rgba(255,255,255,0) 75%),
    radial-gradient(circle at 50% 78%, transparent 0 430px, rgba(255,255,255,.55) 431px 432px, transparent 433px),
    radial-gradient(circle at 50% 78%, transparent 0 540px, rgba(255,255,255,.35) 541px 542px, transparent 543px),
    linear-gradient(180deg, #86C3EC 0%, #A9D6F3 35%, #D2EAF9 68%, #F1F8FD 100%) !important;
  background-attachment: fixed !important;
}
.stApp header { background: transparent !important; }

/* kartu login kaca: gradasi biru muda di atas, putih di bawah */
.st-key-kartu_login {
  background: linear-gradient(180deg, #C9EFFC 0%, #EAF8FE 34%, #FFFFFF 78%) !important;
  border: 1px solid rgba(255,255,255,.95) !important;
  border-radius: 24px !important;
  box-shadow: 0 30px 60px -24px rgba(28,72,128,.38), 0 0 0 7px rgba(255,255,255,.28) !important;
  padding: 2rem 1.6rem 1.4rem !important;
}
.login-kepala { text-align: center; }
.login-ikon {
  width: 60px; height: 60px; margin: 0 auto 1rem; border-radius: 16px; background: #FFFFFF;
  display: flex; align-items: center; justify-content: center;
  box-shadow: 0 8px 18px -8px rgba(24,33,58,.35), inset 0 -2px 0 rgba(24,33,58,.05);
}
.login-ikon img { width: 42px; height: 42px; object-fit: contain; }
.login-kepala h3 { margin: 0 0 .35rem; font-size: 1.35rem; font-weight: 700; color: #111827; padding: 0; }
.login-kepala p { margin: 0 auto; max-width: 300px; color: #6B7280; font-size: .9rem; line-height: 1.45; }

/* isian abu-abu lembut tanpa garis */
.st-key-kartu_login [data-baseweb="input"] {
  background: #EEF1F6 !important; border: 1px solid transparent !important; border-radius: 10px !important;
}
.st-key-kartu_login [data-baseweb="input"]:focus-within { border-color: #9DB3D9 !important; background: #FFFFFF !important; }
.st-key-kartu_login [data-baseweb="base-input"], .st-key-kartu_login input { background: transparent !important; }

/* tombol masuk gelap mengilap */
.st-key-tombol_masuk button {
  background: linear-gradient(180deg, #3D404E 0%, #17181F 100%) !important; color: #FFFFFF !important;
  border: none !important; border-radius: 10px !important; min-height: 2.75rem;
  box-shadow: 0 8px 16px -8px rgba(0,0,0,.55), inset 0 1px 0 rgba(255,255,255,.18) !important;
}
.st-key-tombol_masuk button:hover { background: linear-gradient(180deg, #4A4E5E 0%, #23252E 100%) !important; }
.st-key-tombol_masuk button p { color: #FFFFFF !important; font-weight: 600; }

/* pemisah bertitik di bawah tombol */
.login-pemisah { display: flex; align-items: center; gap: .6rem; color: #9CA3AF; font-size: .78rem; margin-top: .2rem; }
.login-pemisah::before, .login-pemisah::after { content: ""; flex: 1; border-top: 1px dashed #D5DBE5; }
</style>
"""


@lru_cache(maxsize=4)
def _gambar_base64(nama: str) -> str:
    return base64.b64encode((ASET / nama).read_bytes()).decode("ascii")


def gaya_login() -> None:
    """CSS khusus halaman login (latar langit dan kartu kaca)."""
    st.html(_CSS_LOGIN)


def kepala_login(judul: str, keterangan: str) -> None:
    """Ikon logo dalam kotak putih, judul, dan keterangan di bagian atas kartu login."""
    st.html(f"""<div class="login-kepala">
      <div class="login-ikon"><img src="data:image/png;base64,{_gambar_base64('ikon_phoenix.png')}"
           alt="Logo Phoenix Gaming Store"></div>
      <h3>{html.escape(judul)}</h3><p>{html.escape(keterangan)}</p></div>""")


def kartu(nama: str, **kw):
    """Kontainer kartu putih; `nama` harus unik dalam satu halaman."""
    return st.container(border=True, key=f"kartu_{nama}", **kw)


def kepala(judul: str, keterangan: str | None = None) -> None:
    st.title(judul)
    if keterangan:
        st.caption(keterangan)


TINGGI = 360          # tinggi bawaan semua grafik agar seragam
MAKS_NAMA = 30        # batas karakter nama produk/brand di grafik dan tabel


def pendek(teks, n: int = MAKS_NAMA) -> str:
    """Potong teks panjang menjadi maksimal n karakter + "…"."""
    s = str(teks)
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def pendek_unik(nama: pd.Series, n: int = MAKS_NAMA) -> pd.Series:
    """Seperti `pendek`, tetapi nama yang hasil potongnya sama (mis. dua varian ukuran) dipotong di tengah agar
    bagian pembedanya tetap terlihat: "Keyboard Bag … 15x35 cm for 65%…"."""
    import os
    teks = nama.astype(str)
    hasil = teks.map(lambda s: pendek(s, n))
    for _, grup in teks[hasil.duplicated(keep=False)].groupby(hasil):
        awal = len(os.path.commonprefix(grup.tolist()))
        for i, s in grup.items():
            mulai = s.rfind(" ", 0, awal) + 1                       # awal kata tempat nama mulai berbeda
            kepala = " ".join(s.split()[:2])
            hasil[i] = pendek(f"{kepala} … {s[mulai:]}", n) if mulai > len(kepala) else pendek(s, n)
    return hasil


def rp_ringkas(x) -> str:
    """Rupiah ringkas untuk grafik: Rp24,3 jt / Rp1,2 M / Rp850 rb."""
    if x is None or pd.isna(x):
        return "–"
    for batas, akhiran in ((1e9, " M"), (1e6, " jt"), (1e3, " rb")):
        if abs(x) >= batas:
            return "Rp" + angka(x / batas, 1).removesuffix(",0") + akhiran
    return "Rp" + angka(x)


def sumbu_rupiah(fig, maks: float, **kw) -> None:
    """Label sumbu Y dalam rupiah ringkas (Rp20 jt, Rp40 jt, ...) dengan 4–6 garis bantu."""
    import math
    if not maks or maks <= 0:
        return
    kasar = maks / 4
    p = 10 ** math.floor(math.log10(kasar))
    jarak = min(m * p for m in (1, 2, 2.5, 5, 10) if m * p >= kasar)
    nilai = [i * jarak for i in range(int(maks // jarak) + 2)]
    fig.update_yaxes(tickvals=nilai, ticktext=[rp_ringkas(v) for v in nilai], **kw)


_GAYA_TOOLTIP = ("visibility:hidden; position:absolute; z-index:10; background-color:#18213A; color:#FFFFFF; "
                 "padding:4px 8px; font-size:12px; white-space:nowrap; transform:translate(0, -30px)")


def tabel(df: pd.DataFrame, nama: tuple[str, ...] = ("Produk",), format: dict | None = None,
          alt: str | None = None) -> None:
    """Tabel statis (st.table) dengan kolom nama dipotong ±30 karakter; nama lengkap muncul sebagai tooltip saat
    kursor diarahkan. `format` = {kolom: fungsi atau "{:...}"} untuk teks tampilan; angka lain tanpa desimal."""
    df = df.reset_index(drop=True).copy()
    tip = pd.DataFrame("", index=df.index, columns=df.columns)
    for k in (k for k in nama if k in df.columns):
        teks = df[k].astype(str)
        panjang = teks.str.len() > MAKS_NAMA
        tip.loc[panjang, k] = teks[panjang]
        df[k] = pendek_unik(teks)
    sty = df.style.format(precision=0, thousands=".", decimal=",", na_rep="–")
    if format:
        sty = sty.format({k: f for k, f in format.items() if k in df.columns}, na_rep="–")
    if (tip != "").any().any():
        sty = sty.set_tooltips(tip, props=_GAYA_TOOLTIP)
    st.table(sty, hide_index=True, border="horizontal", alt=alt)


def potong_nama(df: pd.DataFrame, *kolom: str) -> pd.DataFrame:
    """Untuk st.dataframe (tidak mendukung tooltip per sel): potong kolom nama menjadi ±30 karakter."""
    df = df.copy()
    for k in kolom:
        if k in df.columns:
            df[k] = pendek_unik(df[k])
    return df


def gaya(fig, tinggi: int = TINGGI, judul: str | None = None):
    """Gaya grafik Plotly yang seragam: judul singkat kiri atas, legenda di antara judul dan grafik."""
    ada_judul = bool(judul or fig.layout.title.text)
    fig.update_layout(
        height=tinggi, separators=",.", barcornerradius=0, bargap=0.35,
        margin=dict(t=84 if ada_judul else 36, b=8, l=8, r=8),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0, title_text="",
                    bgcolor="rgba(0,0,0,0)"),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor="#C9D0DE", font_color=NAVY),
        font=dict(family="Plus Jakarta Sans, sans-serif", color="#4A5572"),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    )
    if judul:
        fig.update_layout(title_text=judul)
    fig.update_layout(title=dict(x=0, xanchor="left", xref="paper", y=1, yref="container", yanchor="top",
                                 pad=dict(t=8), font=dict(size=15, color=NAVY, weight=800)))
    fig.update_xaxes(showgrid=False, linecolor=NAVY, ticks="")
    fig.update_yaxes(gridcolor="#E6EAF2", zeroline=False, linecolor="rgba(0,0,0,0)")
    return fig


def tebal(teks: str) -> str:
    """Amankan teks untuk HTML lalu ubah **tebal** menjadi <b>tebal</b>."""
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(str(teks), quote=False))


def pita(teks: str, label: str = "Artinya", gelap: bool = True) -> None:
    """Pita kesimpulan bergaya laporan. Gelap = kesimpulan ("Artinya"); terang = petunjuk halaman."""
    st.html(f'<div class="ed ed-pita {"gelap" if gelap else "terang"}"><div class="ed-lbl">{html.escape(label)}'
            f'</div><div>{tebal(teks)}</div></div>')


def rupiah(x, ringkas: bool = False) -> str:
    if x is None or pd.isna(x):
        return "–"
    if ringkas and abs(x) >= 1e6:
        return "Rp" + f"{x / 1e6:,.1f}".replace(",", "#").replace(".", ",").replace("#", ".") + " jt"
    return "Rp" + f"{x:,.0f}".replace(",", ".")


def angka(x, des: int = 0) -> str:
    if x is None or pd.isna(x):
        return "–"
    return f"{x:,.{des}f}".replace(",", "#").replace(".", ",").replace("#", ".")


def persen(x, des: int = 1) -> str:
    return "–" if x is None or pd.isna(x) else angka(x, des) + "%"


@st.cache_data(show_spinner="Memuat data penjualan…")
def data_penjualan() -> pd.DataFrame:
    return load_penjualan(get_engine())


@st.cache_data(show_spinner=False)
def data_query(sql: str) -> pd.DataFrame:
    return query(get_engine(), sql)


def hapus_cache():
    st.cache_data.clear()


def butuh_data() -> pd.DataFrame:
    df = data_penjualan()
    if df.empty:
        st.info("Belum ada data. Unggah file ekspor BigSeller di halaman **Manajemen Data**.")
        st.stop()
    return df


def filter_sidebar(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, tuple]:
    """Filter periode, tahun, platform, kategori, brand.
    Mengembalikan (data terfilter, data periode sebelumnya dengan filter yang sama, (awal, akhir))."""
    st.sidebar.space("small")
    st.sidebar.caption(":material/tune: FILTER DATA")
    from analysis.kpi import bulan_lengkap_terakhir
    tmin, tmax = df["tanggal"].min().date(), df["tanggal"].max().date()
    # bawaan: sampai akhir bulan lengkap terakhir (Batasan Masalah), bulan berjalan yang belum lengkap tidak ikut
    akhir_lengkap = bulan_lengkap_terakhir(pd.Timestamp(tmax)).end_time.date()
    t_bawaan = akhir_lengkap if tmin <= akhir_lengkap <= tmax else tmax
    rentang = st.sidebar.date_input("Periode", value=(tmin, t_bawaan), min_value=tmin, max_value=tmax,
                                    format="DD/MM/YYYY",
                                    help="Bawaan: sampai bulan lengkap terakhir. Data bulan berjalan yang belum "
                                         "lengkap dapat dipilih secara manual.")
    awal, akhir = (rentang if isinstance(rentang, (list, tuple)) and len(rentang) == 2 else (tmin, t_bawaan))
    tahun = st.sidebar.multiselect("Tahun", placeholder="Semua", options=sorted(df["tahun"].unique()))
    platform = st.sidebar.multiselect("Platform", placeholder="Semua", options=sorted(df["platform"].unique()))
    kategori = st.sidebar.multiselect("Kategori", placeholder="Semua", options=sorted(df["kategori"].unique()))
    brand = st.sidebar.multiselect("Brand", placeholder="Semua", options=sorted(df["brand"].unique()))

    def terapkan(d):
        if tahun:
            d = d[d["tahun"].isin(tahun)]
        if platform:
            d = d[d["platform"].isin(platform)]
        if kategori:
            d = d[d["kategori"].isin(kategori)]
        if brand:
            d = d[d["brand"].isin(brand)]
        return d

    a, b = pd.Timestamp(awal), pd.Timestamp(akhir)
    sekarang = terapkan(df[(df["tanggal"] >= a) & (df["tanggal"] <= b)])
    panjang = (b - a).days + 1
    pa, pb = a - pd.Timedelta(days=panjang), a - pd.Timedelta(days=1)
    sebelum = terapkan(df[(df["tanggal"] >= pa) & (df["tanggal"] <= pb)])
    return sekarang, sebelum, (a.date(), b.date())


def valid(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["is_penjualan_valid"]]


BULAN_ID = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September",
            "Oktober", "November", "Desember"]


def bulan_tahun(t) -> str:
    t = pd.Timestamp(t)
    return f"{BULAN_ID[t.month - 1]} {t.year}"
