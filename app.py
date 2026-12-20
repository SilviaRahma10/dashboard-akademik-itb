"""Dashboard Akademik (Streamlit) - replika dashboard Power BI
Domain: Mahasiswa Mendaftar, Mahasiswa Aktif, Mahasiswa Lulusan.
Data: CSV agregat/anonim di folder data/ (lihat README.md dan export_queries.dax).
"""
import inspect
from decimal import Decimal, ROUND_HALF_UP
import os
import re
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

st.set_page_config(page_title="Dashboard Akademik", page_icon="🎓", layout="wide")

DATA = Path(os.environ.get("DASHBOARD_DATA_DIR", Path(__file__).parent / "data"))

# Target (goal) sama dengan yang dipakai pada KPI di Power BI
GOAL = dict(pendaftar=100_000, diterima=5_000, acc=0.05, registrasi=5_000,
            ips=3.30, ipk=3.25, sks=8_000, lewat=0.10,
            med_studi=48, med_ipk=3.30, tepat=0.80, predikat=0.50)
PAL = ["#1f5fa8", "#e07b00", "#2a9d8f", "#c0392b", "#7a5ea8",
       "#8c6d46", "#d6619a", "#6b7280", "#9ab51b", "#17a2b8"]
LBL_SELEKSI = {0: "Tidak diterima", 1: "Diterima"}
LBL_REG = {0: "Tidak diterima", 1: "Diterima"}
FILES = ["pendaftar", "pendaftar_provinsi", "pendaftar_sekolah", "pendaftar_desil",
         "akademik", "akademik_ips", "akademik_ditempuh", "lulusan"]


# ---------------------------------------------------------------- data ----
def _clean(col):
    m = re.search(r"\[(.*)\]\s*$", str(col))
    name = m.group(1) if m else str(col).strip()
    return {"desil_pendaftar1.Desil": "Desil"}.get(name, name)


@st.cache_data(show_spinner="Memuat data...")
def load(name):
    path = DATA / f"{name}.csv"
    if not path.exists():
        return None
    # Kenali pemisah dari baris header: tab (hasil copy-paste), titik koma, atau koma
    with open(path, encoding="utf-8-sig") as fh:
        head = fh.readline()
    sep = "\t" if "\t" in head else (";" if head.count(";") > head.count(",") else ",")
    df = pd.read_csv(path, sep=sep, encoding="utf-8-sig")
    df = df.dropna(how="all")
    df.columns = [_clean(c) for c in df.columns]
    for c in df.columns:
        if not pd.api.types.is_numeric_dtype(df[c]):
            t = df[c].astype(str).str.strip()
            ok = t.str.fullmatch(r"-?[\d.,]+") | t.isin(["", "nan"])
            if ok.all() and t.str.contains(r"\d").any():
                if t.str.contains(",").any() and not t.str.contains(r"\.").any():
                    t = t.str.replace(",", ".", regex=False)
                df[c] = pd.to_numeric(t.replace({"": None, "nan": None}), errors="coerce")
    for c in ("Status_Seleksi", "Status_Registrasi"):
        if c in df:
            df[c] = df[c].fillna(0).astype(int)  # kosong (BLANK) = 0, sama seperti SUM di Power BI
    return df


D = {n: load(n) for n in FILES}
missing = [n for n, d in D.items() if d is None]
if missing:
    st.title("Institut Teknologi Bandung")
    st.error("File data belum lengkap. Letakkan file CSV berikut di folder `data/`: "
             + ", ".join(f"`{m}.csv`" for m in missing))
    st.info("Cara membuatnya ada di README.md (jalankan kueri di export_queries.dax).")
    st.stop()

pend, prov, sekolah, desil = (D["pendaftar"], D["pendaftar_provinsi"],
                              D["pendaftar_sekolah"], D["pendaftar_desil"])
akad, ips_dist, ditempuh, lulus = D["akademik"], D["akademik_ips"], D["akademik_ditempuh"], D["lulusan"]

# Warna tetap per program studi (urut abjad), dipakai di semua grafik yang memakai legenda prodi.
_PRODI = sorted(set(pend.Nama_Prodi) | set(akad.Nama_Prodi) | set(lulus.Nama_Prodi))
_PRODI_PAL = list(dict.fromkeys(px.colors.qualitative.Dark24 + px.colors.qualitative.Light24
                                + px.colors.qualitative.Alphabet))
PRODI_COLOR = {n: _PRODI_PAL[i % len(_PRODI_PAL)] for i, n in enumerate(_PRODI)}

for df in (akad, ips_dist, ditempuh):
    df["Semester"] = df["Tahun_Akademik"].astype(str) + " " + df["Jenis_Semester"].astype(str)


# ------------------------------------------------------------- helpers ----
def page_header(subtitle):
    """Judul halaman: nama institusi (besar) dan nama dashboard (lebih kecil) di bawahnya."""
    st.markdown(
        "<h1 style='margin:0;padding:0'>Institut Teknologi Bandung</h1>"
        f"<h3 style='margin:0 0 0.8rem 0;padding:0;font-weight:500;opacity:0.75'>{subtitle}</h3>",
        unsafe_allow_html=True)


def num(v, d=0):
    return f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pct(v, d=1):
    return f"{v * 100:.{d}f}%".replace(".", ",")


_HAS_SPARK = "chart_data" in inspect.signature(st.metric).parameters


def kpi(col, label, value, goal=None, fmt=num, series=None, lower_better=False):
    if series is not None:
        series = pd.Series(list(series)).dropna()
        if (value is None or pd.isna(value)) and len(series):
            value = series.iloc[-1]  # semester terakhir yang nilainya sudah ada
    if value is None or pd.isna(value):
        col.metric(label, "-", border=True)
        return
    delta = None
    if goal:
        # Sama seperti visual KPI Power BI: persentase jarak ke goal bertanda "+" bila
        # sesuai arah yang baik (High is good / Low is good), "-" bila belum mencapai goal.
        diff = (goal - value) / goal if lower_better else (value - goal) / goal
        d = float(Decimal(str(diff * 100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        delta = f"{d:+.2f}".replace("+-", "-").replace(".", ",") + f"% vs goal {fmt(goal)}"
    kw = dict(delta=delta, delta_color="normal", border=True)
    if _HAS_SPARK and series is not None and len(series) > 1:
        kw.update(chart_data=list(series), chart_type="line")
    col.metric(label, fmt(value), **kw)


# Warna tetap untuk setiap kategori, supaya kategori yang sama berwarna sama di semua halaman.
CMAP = {
    "Aktif": "#1f5fa8", "Cuti": "#e07b00", "DO": "#c0392b", "Non-aktif": "#6b7280",
    "Lebih Awal": "#2a9d8f", "Tepat Waktu": "#1f5fa8", "Terlambat": "#c0392b",
    "Summa Cum Laude": "#7a5ea8", "Magna Cum Laude": "#1f5fa8", "Cum Laude": "#2a9d8f",
    "Tanpa Predikat": "#9ca3af",
    "Diterima": "#1f5fa8", "Tidak diterima": "#9ec5e8",
    "Laki-laki": "#1f5fa8", "Perempuan": "#d6619a",
    "Rata-rata IPS": "#1f5fa8", "Rata-rata IPK": "#e07b00",
}


def color_for(name):
    name = str(name or "")
    if name in PRODI_COLOR:  # setiap prodi punya warna tetap di semua grafik
        return PRODI_COLOR[name]
    if name in CMAP:
        return CMAP[name]
    if "Prestasi" in name:   # SNBP
        return "#1f5fa8"
    if "Tes" in name:        # SNBT
        return "#e07b00"
    if "Mandiri" in name:    # SM
        return "#2a9d8f"
    return None


# Nama kolom mentah -> label yang dibaca pengguna (sumbu dan tooltip).
LBL_AX = {"Kategori_Kelulusan": "Kategori", "Predikat_Kelulusan": "Predikat",
          "Status_Akademik": "Status", "SKS_Belum_Lulus": "Jumlah SKS belum lulus",
          "Nama_Provinsi": "Provinsi", "Nama_Sekolah": "Asal sekolah", "Nama_Prodi": "Program studi",
          "Nama_Jalur": "Jalur", "Tahun_Lulus": "Tahun lulus", "Masa_Studi": "Rata-rata masa studi (bulan)",
          "IPS_Bin": "IPS", "Pendaftar": "Jumlah pendaftar", "Mahasiswa": "Jumlah mahasiswa",
          "Lulusan": "Jumlah lulusan", "Nilai": "Rata-rata nilai seleksi", "Acc": "Acceptance rate",
          "IPS": "Rata-rata IPS", "IPK": "Rata-rata IPK", "size": "Jumlah mahasiswa",
          "Tahun": "Tahun", "Desil": "Desil", "Semester": "Semester"}


def _polish(fig):
    # warna konsisten
    for t in fig.data:
        if isinstance(t, go.Pie):
            labels = list(t.labels) if t.labels is not None else []
            t.marker.colors = [color_for(l) or PAL[i % len(PAL)] for i, l in enumerate(labels)]
            continue
        c = color_for(t.name)
        if c:
            t.marker.color = c
            if hasattr(t, "line") and t.line is not None:
                t.line.color = c
        # tooltip memakai label yang rapi
        if getattr(t, "hovertemplate", None):
            h = t.hovertemplate
            for k in sorted(LBL_AX, key=len, reverse=True):
                h = h.replace(f"{k}=", f"{LBL_AX[k]}=")
            t.hovertemplate = h
    fig.for_each_xaxis(lambda a: a.update(title_text=LBL_AX.get(a.title.text, a.title.text)))
    fig.for_each_yaxis(lambda a: a.update(title_text=LBL_AX.get(a.title.text, a.title.text)))
    # format angka Indonesia: koma desimal, titik ribuan (sama dengan kartu KPI)
    fig.update_layout(separators=",.", font=dict(size=12))


def ref_line(fig, xs, y, name, color, dash="dash"):
    """Garis acuan (mis. rata-rata ITB) yang tampil sebagai item legenda."""
    xs = list(xs)
    fig.add_scatter(x=xs, y=[y] * len(xs), mode="lines", name=name, showlegend=True,
                    line=dict(color=color, dash=dash, width=2),
                    hovertemplate=f"{name}<extra></extra>")


def style(fig, title, h=400, legend="top", ltitle=""):
    _polish(fig)
    right = legend == "right"
    title_cfg = dict(text=title, font=dict(size=15), x=0, xanchor="left", y=1, yanchor="top",
                     yref="container", pad=dict(t=14, l=4))
    # Pie/donut: legenda di kanan (vertikal) agar tidak menabrak judul; label kecil disembunyikan.
    if any(isinstance(t, go.Pie) for t in fig.data):
        fig.update_traces(textposition="inside", textinfo="percent")
        fig.update_layout(title=title_cfg, height=h, template="plotly_white", colorway=PAL,
                          margin=dict(l=10, r=10, t=60, b=10),
                          uniformtext=dict(minsize=11, mode="hide"),
                          legend=dict(orientation="v", x=1.02, xanchor="left", y=0.5,
                                      yanchor="middle", title_text=ltitle))
        return fig
    # Grafik lain: legenda di ATAS area grafik (di bawah judul) agar tidak menutupi label sumbu X.
    if right:
        fig.update_layout(title=title_cfg, height=h, template="plotly_white", colorway=PAL,
                          margin=dict(l=10, r=10, t=60, b=10), showlegend=True,
                          legend=dict(orientation="v", x=1.02, xanchor="left", y=1, yanchor="top",
                                      title_text="Program Studi", font=dict(size=10)))
        fig.update_xaxes(automargin=True)
        return fig
    rows = 0
    if fig.layout.showlegend is not False:
        names = [t.name for t in fig.data if t.name and t.showlegend is not False]
        if len(names) > 1:
            rows = max(1, -(-sum(len(n) + 6 for n in names) // 80))  # perkiraan baris legenda
    fig.update_layout(title=title_cfg,
                      height=h,
                      template="plotly_white", colorway=PAL,
                      margin=dict(l=10, r=10, t=62 + 26 * rows, b=10),
                      legend=dict(orientation="h", yanchor="bottom", y=1.03, xanchor="left", x=0,
                                  title_text=ltitle))
    fig.update_xaxes(automargin=True)
    return fig


# Streamlit lama (mis. 1.50) belum punya parameter width di plotly_chart;
# memakai width di sana memunculkan peringatan "keyword arguments deprecated".
_PLOTLY_WIDTH = "width" in inspect.signature(st.plotly_chart).parameters


def show(fig, pick=None):
    # Setiap grafik dibungkus kartu berbingkai, seperti kartu KPI.
    # pick = kolom yang difilter saat batang/titik grafik diklik (cross-filter).
    with st.container(border=True):
        kw = dict(config={"displaylogo": False}) if _PLOTLY_WIDTH else dict(use_container_width=True)
        if pick and _HAS_SELECT:
            key = f"{page}|{fig.layout.title.text}|{st.session_state.nonce}"
            fig.update_layout(clickmode="event+select", dragmode="zoom")
            ev = st.plotly_chart(fig, key=key, on_select="rerun", selection_mode=("points",), **kw)
            _handle(key, pick, fig, ev)
        else:
            st.plotly_chart(fig, **kw)


def dual(x, left, right, title, ltitle, rtitle, bars_left=False, xtitle="Tahun"):
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    cd = [[v] for v in x]
    for i, (n, y) in enumerate(left.items()):
        f = go.Bar if bars_left else go.Scatter
        kw = {} if bars_left else dict(mode="lines+markers")
        fig.add_trace(f(x=x, y=y, name=n, marker_color=PAL[i], customdata=cd, **kw), secondary_y=False)
    for j, (n, y) in enumerate(right.items()):
        fig.add_trace(go.Scatter(x=x, y=y, name=n, mode="lines+markers", customdata=cd,
                                 marker_color=PAL[len(left) + j]), secondary_y=True)
    fig.update_yaxes(title_text=ltitle, secondary_y=False)
    fig.update_yaxes(title_text=rtitle, secondary_y=True, showgrid=False)
    fig.update_xaxes(type="category", title_text=xtitle)
    return style(fig, title)


def yearly(p):
    q = p.assign(Diterima=p.Pendaftar * (p.Status_Seleksi == 1),
                 Registrasi=p.Pendaftar * (p.Status_Registrasi == 1))
    y = q.groupby("Tahun")[["Pendaftar", "Diterima", "Registrasi"]].sum().sort_index()
    y["Acc"] = y.Diterima / y.Pendaftar
    return y


def sem_summary(a):
    g = a.groupby(["Urutan", "Semester"], as_index=False)[
        ["Mahasiswa", "SumIPS", "NIPS", "SumIPK", "NIPK", "SumSKSBelum", "Mhs9Plus"]].sum()
    g["IPS"] = g.SumIPS / g.NIPS
    g["IPK"] = g.SumIPK / g.NIPK
    g["Lewat"] = g.Mhs9Plus / g.Mahasiswa
    return g.sort_values("Urutan")


def year_summary(a):
    """Ringkasan per Tahun Akademik (Ganjil + Genap), sama seperti sumbu tren KPI di Power BI."""
    g = a.groupby("Tahun_Akademik", as_index=False).agg(
        Urutan=("Urutan", "min"), Mahasiswa=("Mahasiswa", "sum"), SumIPS=("SumIPS", "sum"),
        NIPS=("NIPS", "sum"), SumIPK=("SumIPK", "sum"), NIPK=("NIPK", "sum"),
        SumSKSBelum=("SumSKSBelum", "sum"), Mhs9Plus=("Mhs9Plus", "sum"))
    g["IPS"] = g.SumIPS / g.NIPS.where(g.NIPS > 0)
    g["IPK"] = g.SumIPK / g.NIPK.where(g.NIPK > 0)
    g["Lewat"] = g.Mhs9Plus / g.Mahasiswa
    return g.sort_values("Urutan")


def order(df):
    return df.sort_values("Urutan")["Semester"].drop_duplicates().tolist()


def pick_years(label, values, key):
    vals = sorted(values)
    return st.multiselect(label, vals, default=vals, key=key) or vals


# ------------------------------------------------------------- sidebar ----
LOGO = Path(__file__).parent / "logo_itb.png"
if LOGO.exists():
    st.sidebar.image(str(LOGO), width=110)
st.sidebar.markdown(
    "<h2 style='margin:0;padding:0'>" + ("" if LOGO.exists() else "🎓 ") + "Institut Teknologi Bandung</h2>"
    "<p style='margin:0 0 0.5rem 0;font-size:1.05rem;font-weight:500;opacity:0.75'>Dashboard Akademik</p>",
    unsafe_allow_html=True)
PAGES = ["Overview", "Mahasiswa Mendaftar", "Mendaftar: Prodi & Jalur Masuk",
         "Mahasiswa Aktif", "Mahasiswa Aktif: Status Akademik", "Mahasiswa Lulusan"]
page = st.sidebar.radio("Halaman", PAGES)
st.sidebar.divider()
st.sidebar.subheader("Filter")
sel_fak = st.sidebar.multiselect("Fakultas", sorted(pend.Nama_Fakultas.unique()))
pool = pend[pend.Nama_Fakultas.isin(sel_fak)] if sel_fak else pend
sel_prodi = st.sidebar.multiselect("Program Studi", sorted(pool.Nama_Prodi.unique()))


# ------------------------------------------------- filter klik (cross-filter) ----
# Seperti Power BI: klik batang/titik pada grafik -> seluruh halaman ikut terfilter.
ss = st.session_state
for k_, v_ in (("klik", {}), ("owner", {}), ("last", {}), ("nonce", 0)):
    ss.setdefault(k_, v_)
if ss.get("_page") != page:  # filter klik berlaku per halaman, seperti di Power BI
    ss.klik, ss.owner, ss.last = {}, {}, {}
    ss.nonce += 1
    ss._page = page

LABEL = {"Tahun": "Tahun", "Nama_Prodi": "Program Studi", "Nama_Jalur": "Jalur", "Gender": "Gender",
         "Semester": "Semester", "Status_Akademik": "Status", "Tahun_Lulus": "Tahun Lulus",
         "Kategori_Kelulusan": "Kategori Kelulusan", "Predikat_Kelulusan": "Predikat",
         "Angkatan": "Angkatan"}
_HAS_SELECT = "on_select" in inspect.signature(st.plotly_chart).parameters


def _norm(v):
    try:
        f = float(v)
        return str(int(f)) if f.is_integer() else str(f)
    except (TypeError, ValueError):
        return str(v)


def flt(df, ex=()):
    """Filter sidebar + filter klik. `ex` = kolom yang tidak difilter (grafik sumber klik)."""
    if sel_fak:
        df = df[df.Nama_Fakultas.isin(sel_fak)]
    if sel_prodi:
        df = df[df.Nama_Prodi.isin(sel_prodi)]
    for col, vals in ss.klik.items():
        if col in df.columns and col not in ex:
            df = df[df[col].map(_norm).isin(vals)]
    return df


def no_data(df):
    if df.empty:
        st.warning("Tidak ada data untuk kombinasi filter ini.")
        st.stop()


def filter_bar():
    if ss.klik:
        teks = " · ".join(f"**{LABEL.get(c, c)}**: {', '.join(v)}" for c, v in ss.klik.items())
        c1, c2 = st.columns([6, 1])
        c1.info(f"🔎 Filter dari klik grafik: {teks}")
        if c2.button("Reset filter", key="reset_klik"):
            ss.klik, ss.owner, ss.last = {}, {}, {}
            ss.nonce += 1
            st.rerun()
    elif _HAS_SELECT:
        st.caption("💡 Klik batang atau titik pada grafik untuk memfilter grafik lain di halaman ini.")


def _handle(key, pick, fig, ev):
    try:
        pts = ev["selection"]["points"]
    except (KeyError, TypeError):
        pts = getattr(getattr(ev, "selection", None), "points", []) or []
    vals = {c: set() for c in pick}
    for pt in pts:
        cd = pt.get("customdata")
        if cd is None:
            try:
                cd = fig.data[pt["curve_number"]].customdata[pt.get("point_index", pt.get("point_number"))]
            except Exception:
                cd = None
        if cd is None:
            continue
        if isinstance(cd, str) or not hasattr(cd, "__len__"):
            cd = [cd]
        for c, v in zip(pick, cd):
            vals[c].add(_norm(v))
    _apply(key, pick, vals, bool(pts))


def _apply(key, pick, vals, any_selected):
    sig = tuple((c, tuple(sorted(vals[c]))) for c in pick)
    prev = ss.last.get(key)
    if prev == sig:
        return
    ss.last[key] = sig
    if prev is None and not any_selected:
        return
    for c in pick:
        if vals[c]:
            ss.klik[c] = sorted(vals[c])
            ss.owner[c] = key
        elif ss.owner.get(c) == key:
            ss.klik.pop(c, None)
            ss.owner.pop(c, None)
    st.rerun()


# ---------------------------------------------------------------- pages ----
def overview():
    page_header("Overview Akademik")
    filter_bar()
    p, a, l = flt(pend), flt(akad), flt(lulus)
    no_data(p)
    y = yearly(p)
    ya = year_summary(a)
    c = st.columns(4)
    kpi(c[0], "Total Pendaftar", y.Pendaftar.iloc[-1], GOAL["pendaftar"], num, y.Pendaftar)
    kpi(c[1], "Acceptance Rate", y.Acc.iloc[-1], GOAL["acc"], lambda v: num(v, 2), y.Acc, lower_better=True)
    kpi(c[2], "Rata-Rata IPS", None, GOAL["ips"], lambda v: num(v, 2), ya.IPS)
    kpi(c[3], "Rata-Rata IPK", None, GOAL["ipk"], lambda v: num(v, 2), ya.IPK)

    c1, c2 = st.columns(2)
    with c1:
        yt = yearly(flt(pend, ex=["Tahun"]))
        show(dual(yt.index, {"Jumlah Pendaftar": yt.Pendaftar},
                  {"Jumlah Diterima": yt.Diterima, "Jumlah Registrasi Ulang": yt.Registrasi},
                  "Tren Pendaftar, Penerimaan, dan Registrasi Ulang", "Pendaftar",
                  "Diterima / Daftar ulang"), pick=["Tahun"])
    with c2:
        s = sem_summary(flt(akad, ex=["Semester"]))
        fig = go.Figure()
        for n, col in (("Rata-rata IPS", "IPS"), ("Rata-rata IPK", "IPK")):
            fig.add_scatter(x=s.Semester, y=s[col], name=n, mode="lines+markers",
                            customdata=[[v] for v in s.Semester])
        fig.update_xaxes(categoryorder="array", categoryarray=order(s), tickangle=-45)
        show(style(fig, "Rata-Rata IPS & Rata-Rata IPK per Semester"), pick=["Semester"])
    c3, c4 = st.columns(2)
    with c3:
        a2 = flt(akad, ex=["Semester", "Status_Akademik"])
        st_ = a2.groupby(["Urutan", "Semester", "Status_Akademik"], as_index=False).Mahasiswa.sum()
        fig = px.line(st_.sort_values("Urutan"), x="Semester", y="Mahasiswa",
                      color="Status_Akademik", markers=True, custom_data=["Semester", "Status_Akademik"],
                      category_orders={"Semester": order(st_)})
        fig.update_xaxes(tickangle=-45)
        show(style(fig, "Jumlah Mahasiswa menurut Status Akademik"), pick=["Semester", "Status_Akademik"])
    with c4:
        k = flt(lulus, ex=["Tahun_Lulus", "Kategori_Kelulusan"]).groupby(
            ["Tahun_Lulus", "Kategori_Kelulusan"], as_index=False).size()
        fig = px.line(k, x="Tahun_Lulus", y="size", color="Kategori_Kelulusan", markers=True,
                      custom_data=["Tahun_Lulus", "Kategori_Kelulusan"])
        fig.update_xaxes(type="category", title_text="Tahun lulus")
        fig.update_yaxes(title_text="Jumlah mahasiswa")
        show(style(fig, "Distribusi Kategori Kelulusan Mahasiswa"), pick=["Tahun_Lulus", "Kategori_Kelulusan"])


def mendaftar():
    page_header("Mahasiswa Mendaftar")
    yrs = pick_years("Tahun pendaftaran", pend.Tahun.unique(), "y1")
    filter_bar()
    P = pend[pend.Tahun.isin(yrs)]
    p = flt(P)
    no_data(p)
    y = yearly(p)
    c = st.columns(4)
    kpi(c[0], "Total Pendaftar", y.Pendaftar.iloc[-1], GOAL["pendaftar"], num, y.Pendaftar)
    kpi(c[1], "Total Diterima", y.Diterima.iloc[-1], GOAL["diterima"], num, y.Diterima)
    kpi(c[2], "Acceptance Rate", y.Acc.iloc[-1], GOAL["acc"], lambda v: num(v, 2), y.Acc, lower_better=True)
    kpi(c[3], "Total Daftar Ulang", y.Registrasi.iloc[-1], GOAL["registrasi"], num, y.Registrasi)

    c1, c2 = st.columns(2)
    with c1:
        yt = yearly(flt(P, ex=["Tahun"]))
        show(dual(yt.index, {"Jumlah Pendaftar": yt.Pendaftar},
                  {"Jumlah Diterima": yt.Diterima, "Jumlah Registrasi Ulang": yt.Registrasi},
                  "Tren Pendaftar, Penerimaan, dan Registrasi Ulang", "Pendaftar",
                  "Diterima / Daftar ulang"), pick=["Tahun"])
    with c2:
        t = flt(P, ex=["Tahun", "Nama_Prodi"]).groupby(["Tahun", "Nama_Prodi"], as_index=False).Pendaftar.sum()
        if not sel_prodi:
            top = t.groupby("Nama_Prodi").Pendaftar.sum().nlargest(8).index
            t = t[t.Nama_Prodi.isin(top)]
        fig = px.line(t, x="Tahun", y="Pendaftar", color="Nama_Prodi", markers=True,
                      custom_data=["Tahun", "Nama_Prodi"])
        fig.update_xaxes(type="category")
        show(style(fig, "Jumlah Pendaftar per Program Studi",
                   ltitle="" if sel_prodi else "8 prodi teratas:"),
             pick=["Tahun", "Nama_Prodi"])

    c3, c4 = st.columns(2)
    with c3:
        q = flt(prov[prov.Tahun.isin(yrs)])
        g = q.groupby(["Nama_Provinsi", "Status_Seleksi"], as_index=False).Pendaftar.sum()
        top = g.groupby("Nama_Provinsi").Pendaftar.sum().nlargest(12).index
        g = g[g.Nama_Provinsi.isin(top)].assign(Status=lambda d: d.Status_Seleksi.map(LBL_SELEKSI))
        fig = px.bar(g, y="Nama_Provinsi", x="Pendaftar", color="Status", orientation="h")
        fig.update_yaxes(categoryorder="total ascending")
        show(style(fig, "Top 12 Asal Provinsi Pendaftar"))
    with c4:
        q = flt(sekolah[sekolah.Tahun.isin(yrs)])
        g = q.groupby(["Nama_Sekolah", "Status_Registrasi"], as_index=False).Pendaftar.sum()
        top = g.groupby("Nama_Sekolah").Pendaftar.sum().nlargest(12).index
        g = g[g.Nama_Sekolah.isin(top)].assign(Status=lambda d: d.Status_Registrasi.map(LBL_REG))
        fig = px.bar(g, y="Nama_Sekolah", x="Pendaftar", color="Status", orientation="h")
        fig.update_yaxes(categoryorder="total ascending")
        show(style(fig, "Top 12 Asal Sekolah Pendaftar"))
    q = flt(desil[desil.Tahun.isin(yrs)])
    g = q.groupby(["Desil", "Gender"], as_index=False).Pendaftar.sum()
    fig = px.bar(g, x="Desil", y="Pendaftar", color="Gender", barmode="group")
    fig.update_xaxes(type="category")
    show(style(fig, "Distribusi Desil dan Gender Pendaftar", 360))


def prodi_jalur():
    page_header("Mendaftar: Program Studi & Jalur Masuk")
    yrs = pick_years("Tahun pendaftaran", pend.Tahun.unique(), "y2")
    filter_bar()
    base = pend[pend.Tahun.isin(yrs)]
    p = flt(base)
    no_data(p)
    latest = p.Tahun.max()
    def singkat(j):
        return "SNBP" if "Prestasi" in j else "SNBT" if "Tes" in j else "SM" if "Mandiri" in j else j
    urut = {"SNBP": 0, "SNBT": 1, "SM": 2}
    jalur = sorted(base.Nama_Jalur.unique(), key=lambda j: urut.get(singkat(j), 9))
    yy = yearly(p[p.Tahun == latest])
    cols = st.columns(len(jalur) + 1)
    kpi(cols[0], "Acceptance Rate", yy.Acc.iloc[-1], GOAL["acc"], lambda v: num(v, 2), lower_better=True)
    for i, j in enumerate(jalur):
        yj = yearly(p[(p.Tahun == latest) & (p.Nama_Jalur == j)])
        kpi(cols[i + 1], f"Acceptance Rate Jalur {singkat(j)}",
            yj.Acc.iloc[-1] if len(yj) else None, GOAL["acc"], lambda v: num(v, 2), lower_better=True)

    c1, c2 = st.columns([1, 2])
    with c1:
        g = (p.assign(R=p.Pendaftar * (p.Status_Registrasi == 1))
             .groupby("Nama_Jalur", as_index=False).R.sum())
        show(style(px.pie(g, names="Nama_Jalur", values="R", hole=0.35),
                   "Distribusi Penerimaan Mahasiswa berdasarkan Jalur",
                   ltitle="Jalur (mahasiswa registrasi ulang)"))
    with c2:
        # rata-rata acceptance rate per prodi (rata-rata dari angka tiap tahun)
        q = flt(base, ex=["Nama_Prodi"])
        t = q.assign(D=q.Pendaftar * (q.Status_Seleksi == 1)).groupby(
            ["Nama_Prodi", "Tahun"], as_index=False)[["Pendaftar", "D"]].sum()
        t["Acc"] = t.D / t.Pendaftar
        pr = t.groupby("Nama_Prodi", as_index=False).Acc.mean().sort_values("Acc", ascending=False)
        itb = yearly(base).Acc.mean()
        fig = px.bar(pr, x="Nama_Prodi", y="Acc", custom_data=["Nama_Prodi"])
        fig.data[0].update(name="Acceptance rate prodi", showlegend=True,
                           marker_color=PAL[0])
        ref_line(fig, pr.Nama_Prodi, itb, "Rata-rata ITB", PAL[1])
        fig.update_xaxes(tickangle=-60)
        show(style(fig, "Acceptance Rate Program Studi"), pick=["Nama_Prodi"])

    # acceptance rate & nilai per prodi x jalur
    q = flt(base, ex=["Nama_Prodi", "Nama_Jalur"])
    t = q.assign(D=q.Pendaftar * (q.Status_Seleksi == 1)).groupby(
        ["Nama_Prodi", "Nama_Jalur", "Tahun"], as_index=False)[["Pendaftar", "D"]].sum()
    t["Acc"] = t.D / t.Pendaftar
    pj = t.groupby(["Nama_Prodi", "Nama_Jalur"], as_index=False).Acc.mean()
    tb = base.assign(D=base.Pendaftar * (base.Status_Seleksi == 1)).groupby(
        ["Nama_Jalur", "Tahun"], as_index=False)[["Pendaftar", "D"]].sum()
    itb_j = (tb.D / tb.Pendaftar).groupby(tb.Nama_Jalur).mean()
    fig = px.bar(pj, x="Nama_Prodi", y="Acc", color="Nama_Jalur", barmode="group",
                 custom_data=["Nama_Prodi", "Nama_Jalur"])
    xs = sorted(pj.Nama_Prodi.unique())
    for i, j in enumerate(sorted(pj.Nama_Jalur.unique())):
        if j in itb_j:
            ref_line(fig, xs, itb_j[j], f"Rata-rata ITB {singkat(j)}", color_for(j) or PAL[i % len(PAL)], "dot")
    fig.update_xaxes(tickangle=-60)
    show(style(fig, "Acceptance Rate Jalur Masuk per Program Studi", 500),
         pick=["Nama_Prodi", "Nama_Jalur"])

    n = q.groupby(["Nama_Prodi", "Nama_Jalur"], as_index=False)[["SumNilai", "NNilai"]].sum()
    n = n[n.NNilai > 0].assign(Nilai=lambda d: d.SumNilai / d.NNilai)
    nb = base.groupby("Nama_Jalur")[["SumNilai", "NNilai"]].sum()
    itb_n = (nb.SumNilai / nb.NNilai.where(nb.NNilai > 0))
    fig = px.bar(n, x="Nama_Prodi", y="Nilai", color="Nama_Jalur", barmode="group",
                 custom_data=["Nama_Prodi", "Nama_Jalur"])
    xs = sorted(n.Nama_Prodi.unique())
    for i, j in enumerate(sorted(n.Nama_Jalur.unique())):
        if j in itb_n and pd.notna(itb_n[j]):
            ref_line(fig, xs, itb_n[j], f"Rata-rata ITB {singkat(j)}", color_for(j) or PAL[i % len(PAL)], "dot")
    fig.update_xaxes(tickangle=-60)
    show(style(fig, "Rata-Rata Nilai Seleksi per Jalur Masuk dan Program Studi", 500),
         pick=["Nama_Prodi", "Nama_Jalur"])


def aktif_filters():
    yrs = pick_years("Tahun akademik", akad.Tahun_Akademik.unique(), "ta")
    return yrs


def aktif():
    page_header("Mahasiswa Aktif")
    yrs = aktif_filters()
    filter_bar()
    A = akad[akad.Tahun_Akademik.isin(yrs)]
    DT = ditempuh[ditempuh.Tahun_Akademik.isin(yrs)]
    a = flt(A)
    no_data(a)
    s = sem_summary(a)
    last = s.iloc[-1]
    ya = year_summary(a)
    c = st.columns(4)
    kpi(c[0], "Rata-Rata IPS", None, GOAL["ips"], lambda v: num(v, 2), ya.IPS)
    kpi(c[1], "Rata-Rata IPK", None, GOAL["ipk"], lambda v: num(v, 2), ya.IPK)
    kpi(c[2], "Jumlah SKS Belum Lulus", ya.SumSKSBelum.iloc[-1], GOAL["sks"], num, ya.SumSKSBelum,
        lower_better=True)
    kpi(c[3], "Mahasiswa Melewati Masa Studi Normal", ya.Lewat.iloc[-1], GOAL["lewat"],
        lambda v: pct(v), ya.Lewat, lower_better=True)

    c1, c2 = st.columns(2)
    with c1:
        s2 = sem_summary(flt(A, ex=["Semester"]))
        fig = go.Figure()
        for n, col in (("Rata-rata IPS", "IPS"), ("Rata-rata IPK", "IPK")):
            fig.add_scatter(x=s2.Semester, y=s2[col], name=n, mode="lines+markers",
                            customdata=[[v] for v in s2.Semester])
        fig.update_xaxes(categoryorder="array", categoryarray=order(s2), tickangle=-45)
        show(style(fig, "Rata-Rata IPS & Rata-Rata IPK per Semester"), pick=["Semester"])
    with c2:
        a2 = flt(A, ex=["Semester", "Nama_Prodi"])
        t = a2.groupby(["Urutan", "Semester", "Nama_Prodi"], as_index=False)[["SumIPS", "NIPS"]].sum()
        t["IPS"] = t.SumIPS / t.NIPS
        if not sel_prodi:
            top = a2.groupby("Nama_Prodi").Mahasiswa.sum().nlargest(8).index
            t = t[t.Nama_Prodi.isin(top)]
        fig = px.line(t.sort_values("Urutan"), x="Semester", y="IPS", color="Nama_Prodi",
                      markers=True, custom_data=["Semester", "Nama_Prodi"], category_orders={"Semester": order(t)})
        fig.update_xaxes(tickangle=-45)
        show(style(fig, "Rata-Rata IPS per Program Studi",
                   ltitle="" if sel_prodi else "8 prodi terbesar:"),
             pick=["Semester", "Nama_Prodi"])

    c3, c4 = st.columns(2)
    with c3:
        d = flt(DT)
        t = d.groupby(["Urutan", "Semester", "Jumlah_Semester_Ditempuh"], as_index=False)[
            ["SumIPS", "NIPS"]].sum()
        t["IPS"] = t.SumIPS / t.NIPS
        t["Semester ditempuh"] = t.Jumlah_Semester_Ditempuh.astype(str)
        fig = px.line(t.sort_values("Urutan"), x="Semester", y="IPS", color="Semester ditempuh",
                      markers=True, category_orders={"Semester": order(t)})
        fig.update_xaxes(tickangle=-45)
        show(style(fig, "Rata-Rata IPS menurut Jumlah Semester Ditempuh"))
    with c4:
        q = flt(ips_dist[ips_dist.Tahun_Akademik.isin(yrs)])
        g = q.groupby("IPS_Bin", as_index=False).Mahasiswa.sum().sort_values("IPS_Bin")
        fig = px.area(g, x="IPS_Bin", y="Mahasiswa")
        fig.update_xaxes(title_text="Indeks Prestasi Semester (IPS)")
        fig.update_yaxes(title_text="Mahasiswa-semester")
        show(style(fig, "Distribusi IPS Mahasiswa"))

    c5, c6 = st.columns([3, 2])
    with c5:
        a3 = flt(A, ex=["Nama_Prodi"])
        g = a3.groupby("Nama_Prodi", as_index=False)[["SumIPS", "NIPS", "SumSKSBelum", "Mahasiswa"]].sum()
        g["IPS"] = g.SumIPS / g.NIPS
        g["SKS_Belum_Lulus"] = g.SumSKSBelum
        fig = px.scatter(g, x="SKS_Belum_Lulus", y="IPS", color="Nama_Prodi", size="Mahasiswa",
                         size_max=22, custom_data=["Nama_Prodi"])
        fig.update_xaxes(title_text="Jumlah SKS belum lulus")
        fig.update_yaxes(title_text="Rata-rata IPS")
        show(style(fig, "Relasi SKS Belum Lulus terhadap IPS per Prodi", 460, legend="right"),
             pick=["Nama_Prodi"])
    with c6:
        d = flt(DT)
        d = d[d.Semester == last.Semester]
        g = d.groupby("Jumlah_Semester_Ditempuh", as_index=False).Mahasiswa.sum()
        g["Jumlah_Semester_Ditempuh"] = g.Jumlah_Semester_Ditempuh.astype(str)
        show(style(px.pie(g, names="Jumlah_Semester_Ditempuh", values="Mahasiswa", hole=0.45),
                   "Jumlah Semester Ditempuh", 420, ltitle=f"Semester ditempuh<br>({last.Semester})"))


def status():
    page_header("Mahasiswa Aktif: Status Akademik")
    yrs = aktif_filters()
    filter_bar()
    A = akad[akad.Tahun_Akademik.isin(yrs)]
    a = flt(A)
    no_data(a)
    a1 = flt(A, ex=["Semester", "Status_Akademik"])
    t = a1.groupby(["Urutan", "Semester", "Status_Akademik"], as_index=False).Mahasiswa.sum()
    fig = px.bar(t.sort_values("Urutan"), y="Semester", x="Mahasiswa", color="Status_Akademik",
                 orientation="h", custom_data=["Semester", "Status_Akademik"],
                 category_orders={"Semester": order(t)[::-1]})
    fig.update_layout(barnorm="percent")
    fig.update_xaxes(title_text="Persentase mahasiswa (%)")
    show(style(fig, "Persentase Status Akademik Mahasiswa", 460), pick=["Semester", "Status_Akademik"])

    statuses = sorted(a.Status_Akademik.unique())
    pilih = st.selectbox("Status yang dianalisis", statuses,
                         index=statuses.index("Cuti") if "Cuti" in statuses else 0)
    c1, c2 = st.columns([3, 2])
    with c1:
        a2 = flt(A, ex=["Nama_Prodi"])
        g = a2[a2.Status_Akademik == pilih].groupby(["Nama_Prodi", "Semester"], as_index=False).Mahasiswa.sum()
        g = g.groupby("Nama_Prodi", as_index=False).Mahasiswa.mean().sort_values("Mahasiswa", ascending=False)
        fig = px.bar(g, x="Nama_Prodi", y="Mahasiswa", custom_data=["Nama_Prodi"])
        if len(g):
            fig.data[0].update(name=f"Rata-rata mahasiswa {pilih} per semester", showlegend=True,
                               marker_color=color_for(pilih) or PAL[0])
            ref_line(fig, g.Nama_Prodi, g.Mahasiswa.mean(),
                     f"Rata-rata semua prodi ({num(g.Mahasiswa.mean(), 1)})", "#374151")
        fig.update_xaxes(tickangle=-60)
        fig.update_yaxes(title_text="Rata-rata mahasiswa per semester")
        show(style(fig, f"Distribusi Mahasiswa {pilih} per Prodi", 460),
             pick=["Nama_Prodi"])
    with c2:
        g = a[a.Status_Akademik == pilih].groupby("Nama_Prodi", as_index=False).Mahasiswa.sum()
        st.metric(f"Total mahasiswa-semester berstatus {pilih}", num(g.Mahasiswa.sum()), border=True)
        st.caption("Satu mahasiswa dihitung satu kali per semester.")
    a4 = flt(A, ex=["Angkatan"])
    pv = (a4[a4.Status_Akademik == pilih]
          .pivot_table(index="Angkatan", columns="Semester", values="Mahasiswa",
                       aggfunc="sum")
          .reindex(columns=order(a4)).dropna(axis=1, how="all"))
    pv.index = pv.index.astype(str)
    pv.loc["Total"] = pv.sum()
    with st.container(border=True):
        st.markdown(f"<div style='font-size:15px;font-weight:600;padding:4px 0 6px 4px'>"
                    f"Distribusi Mahasiswa {pilih} per Angkatan</div>", unsafe_allow_html=True)
        tbl = pv.fillna(0).astype(int).replace(0, pd.NA)
        if "on_select" in inspect.signature(st.dataframe).parameters:
            key = f"{page}|pivot|{ss.nonce}"
            ev = st.dataframe(tbl, width="stretch", key=key, on_select="rerun",
                              selection_mode="multi-row")
            try:
                rows = ev["selection"]["rows"]
            except (KeyError, TypeError):
                rows = []
            angk = {str(tbl.index[i]) for i in rows if str(tbl.index[i]) != "Total"}
            _apply(key, ["Angkatan"], {"Angkatan": {_norm(v) for v in angk}}, bool(angk))
        else:
            st.dataframe(tbl, width="stretch")


def lulusan():
    page_header("Mahasiswa Lulusan")
    yrs = pick_years("Tahun lulus", lulus.Tahun_Lulus.unique(), "tl")
    filter_bar()
    L = lulus[lulus.Tahun_Lulus.isin(yrs)]
    l = flt(L)
    no_data(l)
    g = l.groupby("Tahun_Lulus")
    med_ipk, med_ms = g.IPK_Lulus.median(), g.Masa_Studi_Bulan.median()
    tepat = g.apply(lambda d: (d.Kategori_Kelulusan == "Tepat Waktu").mean(), include_groups=False)
    pred = g.apply(lambda d: (d.Predikat_Kelulusan != "Tanpa Predikat").mean(), include_groups=False)
    c = st.columns(4)
    kpi(c[0], "Median Masa Studi (bulan)", med_ms.iloc[-1], GOAL["med_studi"], num, med_ms, lower_better=True)
    kpi(c[1], "Median IPK Lulusan", med_ipk.iloc[-1], GOAL["med_ipk"], lambda v: num(v, 2), med_ipk)
    kpi(c[2], "Persentase Lulusan Tepat Waktu", tepat.iloc[-1], GOAL["tepat"], pct, tepat)
    kpi(c[3], "Persentase Lulus Predikat Summa-Magna Cumlaude", pred.iloc[-1],
        GOAL["predikat"], pct, pred)

    avg = flt(L, ex=["Tahun_Lulus"]).groupby("Tahun_Lulus")[
        ["Masa_Studi_Bulan", "Jumlah_Semester_Ditempuh", "IPK_Lulus"]].mean()
    c1, c2 = st.columns(2)
    with c1:
        show(dual(avg.index, {"Rata-rata masa studi (bulan)": avg.Masa_Studi_Bulan},
                  {"Rata-rata semester lulus": avg.Jumlah_Semester_Ditempuh},
                  "Tren Rata-Rata Masa Studi dan Semester Lulus", "Bulan", "Semester",
                  xtitle="Tahun lulus"), pick=["Tahun_Lulus"])
    with c2:
        fig = px.line(avg.reset_index(), x="Tahun_Lulus", y="IPK_Lulus", markers=True,
                      custom_data=["Tahun_Lulus"])
        fig.update_xaxes(type="category", title_text="Tahun lulus")
        fig.update_yaxes(title_text="Rata-rata IPK")
        show(style(fig, "Tren Rata-Rata IPK Lulusan"), pick=["Tahun_Lulus"])
    c3, c4 = st.columns(2)
    with c3:
        k = flt(L, ex=["Tahun_Lulus", "Predikat_Kelulusan"]).groupby(
            ["Tahun_Lulus", "Predikat_Kelulusan"], as_index=False).size()
        fig = px.line(k, x="Tahun_Lulus", y="size", color="Predikat_Kelulusan", markers=True,
                      custom_data=["Tahun_Lulus", "Predikat_Kelulusan"])
        fig.update_xaxes(type="category", title_text="Tahun lulus")
        fig.update_yaxes(title_text="Jumlah mahasiswa")
        show(style(fig, "Distribusi Predikat Kelulusan Mahasiswa"), pick=["Tahun_Lulus", "Predikat_Kelulusan"])
    with c4:
        k = flt(L, ex=["Tahun_Lulus", "Kategori_Kelulusan"]).groupby(
            ["Tahun_Lulus", "Kategori_Kelulusan"], as_index=False).size()
        fig = px.line(k, x="Tahun_Lulus", y="size", color="Kategori_Kelulusan", markers=True,
                      custom_data=["Tahun_Lulus", "Kategori_Kelulusan"])
        fig.update_xaxes(type="category", title_text="Tahun lulus")
        fig.update_yaxes(title_text="Jumlah mahasiswa")
        show(style(fig, "Distribusi Kategori Kelulusan Mahasiswa"), pick=["Tahun_Lulus", "Kategori_Kelulusan"])
    pr = flt(L, ex=["Nama_Prodi"]).groupby("Nama_Prodi", as_index=False).agg(
        Masa_Studi=("Masa_Studi_Bulan", "mean"), IPK=("IPK_Lulus", "mean"),
        Lulusan=("IPK_Lulus", "size"))
    fig = px.scatter(pr, x="Masa_Studi", y="IPK", color="Nama_Prodi", size="Lulusan", size_max=22,
                     hover_name="Nama_Prodi", custom_data=["Nama_Prodi"])
    fig.update_xaxes(title_text="Rata-rata masa studi (bulan)")
    fig.update_yaxes(title_text="Rata-rata IPK")
    show(style(fig, "Hubungan Masa Studi x IPK Lulusan per Program Studi", 520, legend="right"),
         pick=["Nama_Prodi"])


{"Overview": overview, "Mahasiswa Mendaftar": mendaftar,
 "Mendaftar: Prodi & Jalur Masuk": prodi_jalur, "Mahasiswa Aktif": aktif,
 "Mahasiswa Aktif: Status Akademik": status, "Mahasiswa Lulusan": lulusan}[page]()
