"""Dasbor UMKM Kuliner - template dari Bibit Data.

Fitur: kalkulator HPP, uji harga, catatan harian, dan peringatan kebocoran laba.
Data TIDAK disimpan di server: pengguna menyimpan dan memuat file datanya sendiri.

Jalankan:  streamlit run app.py
"""

import json
from datetime import date, timedelta

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

NAVY = "#14284B"
GREEN = "#17603F"
SAGE = "#85B09A"
RED = "#B4412F"
AMBER = "#C98A1B"
GRID = "#E5E7EB"

KOL_BAHAN = ["Produk", "Bahan", "Pemasok", "Harga beli (Rp)", "Isi per beli", "Satuan", "Dipakai per porsi"]
KOL_PRODUK = ["Produk", "Harga jual (Rp)", "Kemasan per porsi (Rp)", "Lain-lain per porsi (Rp)", "Volume per bulan (porsi)"]
KOL_HARIAN = ["Tanggal", "Produk", "Porsi terjual", "Porsi batal/gagal", "Pemasukan (Rp)", "Pengeluaran (Rp)"]

KOL_PAKET = ["Nama paket", "Produk 1", "Jml 1", "Produk 2", "Jml 2", "Produk 3", "Jml 3", "Harga paket (Rp)"]
KOL_STOK = ["Bahan", "Satuan", "Stok sekarang", "Stok minimum"]
TABEL = {
    "bahan": (KOL_BAHAN, ["Harga beli (Rp)", "Isi per beli", "Dipakai per porsi"]),
    "produk": (KOL_PRODUK, KOL_PRODUK[1:]),
    "harian": (KOL_HARIAN, KOL_HARIAN[2:]),
    "paket": (KOL_PAKET, ["Jml 1", "Jml 2", "Jml 3", "Harga paket (Rp)"]),
    "stok": (KOL_STOK, ["Stok sekarang", "Stok minimum"]),
}

BATAS_BATAL = 5.0       # persen porsi batal/gagal yang dianggap wajar
BATAS_PEMASOK = 60.0    # persen biaya bahan dari satu pemasok yang dianggap berisiko


# ----------------------------------------------------------------- utilitas
def rp(nilai: float) -> str:
    teks = f"{abs(nilai):,.0f}".replace(",", ".")
    return f"-Rp{teks}" if nilai < 0 else f"Rp{teks}"


def angka(seri: pd.Series) -> pd.Series:
    return pd.to_numeric(seri, errors="coerce").fillna(0)


def kosong() -> dict:
    return {
        "bahan": pd.DataFrame(columns=KOL_BAHAN).astype(
            {"Produk": "object", "Bahan": "object", "Pemasok": "object", "Satuan": "object",
             "Harga beli (Rp)": "float64", "Isi per beli": "float64", "Dipakai per porsi": "float64"}),
        "produk": pd.DataFrame(columns=KOL_PRODUK).astype(
            {"Produk": "object", "Harga jual (Rp)": "float64", "Kemasan per porsi (Rp)": "float64",
             "Lain-lain per porsi (Rp)": "float64", "Volume per bulan (porsi)": "float64"}),
        "harian": pd.DataFrame(columns=KOL_HARIAN).astype(
            {"Tanggal": "object", "Produk": "object", "Porsi terjual": "float64",
             "Porsi batal/gagal": "float64", "Pemasukan (Rp)": "float64", "Pengeluaran (Rp)": "float64"}),
        "paket": pd.DataFrame(columns=KOL_PAKET).astype(
            {"Nama paket": "object", "Produk 1": "object", "Produk 2": "object", "Produk 3": "object",
             "Jml 1": "float64", "Jml 2": "float64", "Jml 3": "float64", "Harga paket (Rp)": "float64"}),
        "stok": pd.DataFrame(columns=KOL_STOK).astype(
            {"Bahan": "object", "Satuan": "object", "Stok sekarang": "float64", "Stok minimum": "float64"}),
    }


def contoh() -> dict:
    """Data fiktif untuk demonstrasi (bukan data klien mana pun)."""
    bahan = pd.DataFrame(
        [
            ("Nasi Ayam Crispy", "Ayam potong", "Pasar Pagi", 38000, 1000, "gram", 90),
            ("Nasi Ayam Crispy", "Beras", "Toko Sembako B", 15000, 1000, "gram", 120),
            ("Nasi Ayam Crispy", "Tepung bumbu", "Toko Sembako B", 20000, 1000, "gram", 30),
            ("Nasi Ayam Crispy", "Minyak goreng", "Toko Sembako B", 18000, 1000, "ml", 40),
            ("Nasi Ayam Crispy", "Saus sambal", "Toko Sembako B", 25000, 1000, "gram", 25),
            ("Nasi Ayam Crispy", "Sayur pendamping", "Pasar Pagi", 10000, 1000, "gram", 50),
            ("Es Teh Manis", "Teh", "Toko Sembako B", 12000, 250, "gram", 5),
            ("Es Teh Manis", "Gula", "Toko Sembako B", 16000, 1000, "gram", 25),
            ("Es Teh Manis", "Es batu", "Pasar Pagi", 8000, 5000, "gram", 150),
        ],
        columns=KOL_BAHAN,
    )
    produk = pd.DataFrame(
        [
            ("Nasi Ayam Crispy", 13000, 1500, 800, 600),
            ("Es Teh Manis", 5000, 600, 200, 400),
        ],
        columns=KOL_PRODUK,
    )
    baris = []
    mulai = date.today() - timedelta(days=13)
    for i in range(14):
        tgl = mulai + timedelta(days=i)
        terjual = 18 + (i * 7) % 9
        batal = 3 if i % 5 == 0 else (1 if i % 3 == 0 else 0)
        baris.append((tgl, "Nasi Ayam Crispy", terjual, batal, terjual * 13000, (terjual + batal) * 9600))
        t2 = 14 + (i * 5) % 8
        baris.append((tgl, "Es Teh Manis", t2, 0, t2 * 5000, t2 * 1700))
    harian = pd.DataFrame(baris, columns=KOL_HARIAN)
    paket = pd.DataFrame(
        [
            ("Paket Hemat", "Nasi Ayam Crispy", 1, "Es Teh Manis", 1, None, None, 16000),
            ("Paket Berdua", "Nasi Ayam Crispy", 2, "Es Teh Manis", 2, None, None, 34000),
        ],
        columns=KOL_PAKET,
    )
    stok = pd.DataFrame(
        [
            ("Ayam potong", "gram", 4000, 3000),
            ("Beras", "gram", 12000, 5000),
            ("Tepung bumbu", "gram", 5000, 1000),
            ("Minyak goreng", "ml", 10000, 2000),
            ("Saus sambal", "gram", 3000, 500),
            ("Sayur pendamping", "gram", 2000, 1000),
            ("Teh", "gram", 400, 100),
            ("Gula", "gram", 3000, 500),
            ("Es batu", "gram", 30000, 5000),
        ],
        columns=KOL_STOK,
    )
    return {"bahan": bahan, "produk": produk, "harian": harian, "paket": paket, "stok": stok}


def hitung(bahan: pd.DataFrame, produk: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Kembalikan (tabel produk dengan HPP & margin, tabel bahan dengan biaya per porsi)."""
    b = bahan.copy()
    for k in ["Harga beli (Rp)", "Isi per beli", "Dipakai per porsi"]:
        b[k] = angka(b[k])
    b["Produk"] = b["Produk"].fillna("").astype(str).str.strip()
    b["Biaya per porsi"] = np.where(b["Isi per beli"] > 0, b["Harga beli (Rp)"] / b["Isi per beli"].replace(0, np.nan) * b["Dipakai per porsi"], 0.0)
    b["Biaya per porsi"] = angka(pd.Series(b["Biaya per porsi"], index=b.index))

    p = produk.copy()
    p["Produk"] = p["Produk"].fillna("").astype(str).str.strip()
    p = p[p["Produk"] != ""].reset_index(drop=True)
    for k in KOL_PRODUK[1:]:
        p[k] = angka(p[k])
    biaya_bahan = b.groupby("Produk")["Biaya per porsi"].sum()
    p["Biaya bahan"] = p["Produk"].map(biaya_bahan).fillna(0.0)
    p["HPP"] = p["Biaya bahan"] + p["Kemasan per porsi (Rp)"] + p["Lain-lain per porsi (Rp)"]
    p["Untung per porsi"] = p["Harga jual (Rp)"] - p["HPP"]
    p["Margin"] = np.where(p["Harga jual (Rp)"] > 0, p["Untung per porsi"] / p["Harga jual (Rp)"].replace(0, np.nan), 0.0)
    p["Margin"] = angka(pd.Series(p["Margin"], index=p.index))
    p["Laba bulanan"] = p["Untung per porsi"] * p["Volume per bulan (porsi)"]
    return p, b


def konsentrasi_pemasok(b: pd.DataFrame, p: pd.DataFrame) -> pd.Series:
    """Porsi biaya bahan bulanan per pemasok (persen)."""
    if b.empty or p.empty:
        return pd.Series(dtype=float)
    vol = p.set_index("Produk")["Volume per bulan (porsi)"]
    bb = b.copy()
    bb["Biaya bulanan"] = bb["Biaya per porsi"] * bb["Produk"].map(vol).fillna(0)
    bb["Pemasok"] = bb["Pemasok"].fillna("").astype(str).str.strip().replace("", "(tanpa nama)")
    total = bb["Biaya bulanan"].sum()
    if total <= 0:
        return pd.Series(dtype=float)
    return (bb.groupby("Pemasok")["Biaya bulanan"].sum() / total * 100).sort_values(ascending=False)


def hitung_paket(paket: pd.DataFrame, p: pd.DataFrame, target: float) -> pd.DataFrame:
    """Harga normal, HPP, untung, margin, diskon, dan harga minimum tiap paket."""
    peta = p.set_index("Produk")[["Harga jual (Rp)", "HPP"]] if not p.empty else pd.DataFrame(columns=["Harga jual (Rp)", "HPP"])
    baris = []
    for _, r in paket.iterrows():
        nama = str(r["Nama paket"]).strip() if pd.notna(r["Nama paket"]) else ""
        if not nama:
            continue
        normal = hpp = 0.0
        isi = []
        for i in (1, 2, 3):
            prod = r[f"Produk {i}"]
            jml = pd.to_numeric(r[f"Jml {i}"], errors="coerce")
            if pd.isna(jml) or jml <= 0 or pd.isna(prod) or prod not in peta.index:
                continue
            normal += jml * peta.loc[prod, "Harga jual (Rp)"]
            hpp += jml * peta.loc[prod, "HPP"]
            isi.append(f"{jml:g}x {prod}")
        harga = float(pd.to_numeric(r["Harga paket (Rp)"], errors="coerce") or 0)
        untung = harga - hpp
        baris.append({
            "Paket": nama, "Isi": ", ".join(isi), "Harga normal": normal, "Harga paket": harga,
            "Diskon": (1 - harga / normal) if normal > 0 else 0.0, "HPP": hpp, "Untung": untung,
            "Margin": untung / harga if harga > 0 else 0.0,
            "Harga minimum": hpp / (1 - target / 100) if target < 100 else 0.0,
        })
    return pd.DataFrame(baris)


def hitung_stok(bahan: pd.DataFrame, produk: pd.DataFrame, stok: pd.DataFrame, batas_hari: int) -> pd.DataFrame:
    """Sisa hari stok dari pemakaian = dipakai per porsi x volume bulanan / 30."""
    vol = produk.assign(Produk=produk["Produk"].fillna("").astype(str).str.strip()).set_index("Produk")["Volume per bulan (porsi)"]
    b = bahan.copy()
    b["Kunci"] = b["Bahan"].fillna("").astype(str).str.strip().str.lower()
    b["Pakai bulanan"] = angka(b["Dipakai per porsi"]) * b["Produk"].fillna("").astype(str).str.strip().map(angka(vol)).fillna(0)
    kebutuhan = b[b["Kunci"] != ""].groupby("Kunci")["Pakai bulanan"].sum()

    s = stok.copy()
    s["Bahan"] = s["Bahan"].fillna("").astype(str).str.strip()
    s = s[s["Bahan"] != ""].reset_index(drop=True)
    s["Stok sekarang"] = angka(s["Stok sekarang"])
    s["Stok minimum"] = angka(s["Stok minimum"])
    s["Pakai per hari"] = s["Bahan"].str.lower().map(kebutuhan).fillna(0.0) / 30
    s["Sisa hari"] = np.where(s["Pakai per hari"] > 0, s["Stok sekarang"] / s["Pakai per hari"].replace(0, np.nan), np.nan)
    s["Perlu beli (7 hari)"] = np.maximum(0, s["Pakai per hari"] * 7 - s["Stok sekarang"])
    merah = (s["Sisa hari"] < batas_hari) | ((s["Stok minimum"] > 0) & (s["Stok sekarang"] <= s["Stok minimum"]))
    kuning = s["Sisa hari"] < batas_hari * 2
    s["Status"] = np.where(merah, "🔴 Beli sekarang", np.where(kuning, "🟡 Segera beli", "🟢 Aman"))
    return s


def rapikan_harian(h: pd.DataFrame) -> pd.DataFrame:
    h = h.copy()
    h["Tanggal"] = pd.to_datetime(h["Tanggal"], errors="coerce")
    h = h.dropna(subset=["Tanggal"])
    for k in KOL_HARIAN[2:]:
        h[k] = angka(h[k])
    h["Laba"] = h["Pemasukan (Rp)"] - h["Pengeluaran (Rp)"]
    return h


def ke_json(data: dict, nama: str, target: int) -> str:
    keluar = {"versi": 1, "nama_usaha": nama, "target_margin": target}
    for kunci, df in data.items():
        d = df.copy()
        if "Tanggal" in d.columns:
            d["Tanggal"] = pd.to_datetime(d["Tanggal"], errors="coerce").dt.strftime("%Y-%m-%d")
        keluar[kunci] = json.loads(d.to_json(orient="records", force_ascii=False))
    return json.dumps(keluar, ensure_ascii=False, indent=2)


def dari_json(teks: str) -> tuple[dict, str, int]:
    isi = json.loads(teks)
    hasil = {}
    for kunci, (kolom, numerik) in TABEL.items():
        df = pd.DataFrame(isi.get(kunci, []))
        for k in kolom:
            if k not in df.columns:
                df[k] = None
        df = df[kolom].copy()
        for k in numerik:
            df[k] = pd.to_numeric(df[k], errors="coerce").astype("float64")
        if kunci == "harian":
            df["Tanggal"] = pd.to_datetime(df["Tanggal"], errors="coerce").dt.date
        hasil[kunci] = df
    return hasil, str(isi.get("nama_usaha", "")), int(isi.get("target_margin", 30))


def tata(fig: go.Figure, tinggi: int = 340) -> go.Figure:
    fig.update_layout(height=tinggi, margin=dict(l=10, r=10, t=45, b=10), plot_bgcolor="white",
                      font=dict(size=13), legend=dict(orientation="h", y=-0.2))
    fig.update_yaxes(gridcolor=GRID)
    return fig


# ---- UI ---------------------------------------------------------------------
st.set_page_config(page_title="Dasbor UMKM Kuliner | Bibit Data", page_icon="🌱", layout="wide")
st.markdown(
    f"""<style>
      h1, h2, h3 {{ color: {NAVY}; }}
      .block-container {{ padding-top: 2rem; max-width: 1200px; }}
      .callout {{ border-left: 5px solid {GREEN}; background: #F2F6F4; padding: .8rem 1.1rem;
                 border-radius: 4px; margin: .4rem 0 1rem 0; }}
    </style>""",
    unsafe_allow_html=True,
)

if "versi" not in st.session_state:
    st.session_state.versi = 0
    st.session_state.dasar = contoh()
    st.session_state.mode_contoh = True

with st.sidebar:
    st.markdown("## 🌱 Dasbor UMKM Kuliner")
    nama_usaha = st.text_input("Nama usaha", value=st.session_state.get("nama_usaha", ""), placeholder="mis. Warung Bu Sari")
    target_margin = st.slider("Target margin untung per porsi (%)", 10, 70, int(st.session_state.get("target_margin", 30)))
    batas_stok = st.slider("Peringatan stok (hari tersisa)", 1, 7, 3)
    st.session_state.nama_usaha = nama_usaha
    st.session_state.target_margin = target_margin

st.title(f"Dasbor {nama_usaha}" if nama_usaha.strip() else "Dasbor UMKM Kuliner")
if st.session_state.mode_contoh:
    st.warning("Anda sedang melihat **data contoh (fiktif)**. Ganti dengan data usaha Anda lewat tombol **Kosongkan data** di menu samping.")

tab_dasbor, tab_hpp, tab_harga, tab_paket, tab_harian, tab_stok, tab_panduan = st.tabs(
    ["📊 Dasbor", "🧮 Kalkulator HPP", "💰 Uji Harga", "🎁 Paket", "📝 Catatan Harian", "📦 Stok Bahan", "ℹ️ Panduan"]
)
v = st.session_state.versi
dasar = st.session_state.dasar

# ---- Kalkulator HPP (dirender dulu agar tab lain memakai angka terbaru)
with tab_hpp:
    st.subheader("1. Daftar produk")
    st.caption("Satu baris per menu. Volume = perkiraan porsi terjual per bulan.")
    produk_in = st.data_editor(
        dasar["produk"], num_rows="dynamic", hide_index=True, width="stretch", key=f"ed_produk_{v}",
        column_config={
            "Produk": st.column_config.TextColumn("Produk", required=True),
            "Harga jual (Rp)": st.column_config.NumberColumn(min_value=0, step=500, format="%d"),
            "Kemasan per porsi (Rp)": st.column_config.NumberColumn(min_value=0, step=100, format="%d"),
            "Lain-lain per porsi (Rp)": st.column_config.NumberColumn(min_value=0, step=100, format="%d",
                                                                      help="Gas, listrik, tenaga, dll. per porsi"),
            "Volume per bulan (porsi)": st.column_config.NumberColumn(min_value=0, step=10, format="%d"),
        },
    )
    nama_produk = [x for x in produk_in["Produk"].dropna().astype(str).str.strip().tolist() if x]

    st.subheader("2. Bahan baku per porsi")
    st.caption("Isi harga beli dan isi kemasan beli (mis. 38000 untuk 1000 gram), lalu berapa yang dipakai untuk 1 porsi (satuan sama).")
    bahan_in = st.data_editor(
        dasar["bahan"], num_rows="dynamic", hide_index=True, width="stretch", key=f"ed_bahan_{v}",
        column_config={
            "Produk": st.column_config.SelectboxColumn("Produk", options=nama_produk, required=True),
            "Bahan": st.column_config.TextColumn("Bahan", required=True),
            "Pemasok": st.column_config.TextColumn("Pemasok", help="Dipakai untuk mengecek ketergantungan pada satu pemasok"),
            "Harga beli (Rp)": st.column_config.NumberColumn(min_value=0, step=500, format="%d"),
            "Isi per beli": st.column_config.NumberColumn(min_value=0, step=1, format="%d"),
            "Satuan": st.column_config.TextColumn("Satuan", help="gram, ml, butir, dll."),
            "Dipakai per porsi": st.column_config.NumberColumn(min_value=0, step=1, format="%.1f"),
        },
    )

    tabel_p, tabel_b = hitung(bahan_in, produk_in)

    st.subheader("3. Hasil: HPP dan margin per produk")
    if tabel_p.empty:
        st.info("Tambahkan minimal satu produk pada tabel di atas.")
    else:
        tampil = tabel_p[["Produk", "Harga jual (Rp)", "Biaya bahan", "HPP", "Untung per porsi", "Margin", "Laba bulanan"]].copy()
        st.dataframe(
            tampil, hide_index=True, width="stretch",
            column_config={
                "Harga jual (Rp)": st.column_config.NumberColumn(format="Rp%d"),
                "Biaya bahan": st.column_config.NumberColumn(format="Rp%d"),
                "HPP": st.column_config.NumberColumn(format="Rp%d", help="Biaya bahan + kemasan + lain-lain per porsi"),
                "Untung per porsi": st.column_config.NumberColumn(format="Rp%d"),
                "Margin": st.column_config.ProgressColumn(min_value=0, max_value=1, format="percent"),
                "Laba bulanan": st.column_config.NumberColumn(format="Rp%d"),
            },
        )
        rincian = tabel_b[tabel_b["Produk"] != ""][["Produk", "Bahan", "Biaya per porsi"]]
        if not rincian.empty:
            with st.expander("Lihat porsi biaya tiap bahan"):
                fig = go.Figure()
                for prod, grup in rincian.groupby("Produk"):
                    fig.add_bar(x=grup["Bahan"], y=grup["Biaya per porsi"], name=prod)
                fig.update_layout(barmode="group", title="Biaya bahan per porsi (Rp)")
                st.plotly_chart(tata(fig), width="stretch")

# ---- Uji harga
with tab_harga:
    st.subheader("Simulasi uji kenaikan harga")
    if tabel_p.empty:
        st.info("Isi dulu produk dan bahan di tab Kalkulator HPP.")
    else:
        pilih = st.selectbox("Produk", tabel_p["Produk"].tolist())
        r = tabel_p[tabel_p["Produk"] == pilih].iloc[0]
        harga_lama = float(r["Harga jual (Rp)"])
        hpp = float(r["HPP"])
        vol = float(r["Volume per bulan (porsi)"])
        untung_lama = harga_lama - hpp

        if harga_lama <= 0:
            st.warning("Isi harga jual produk ini terlebih dahulu.")
        else:
            c1, c2 = st.columns(2)
            default = int(round(harga_lama * 1.1 / 500) * 500)
            harga_baru = c1.slider("Harga jual baru (Rp)", int(harga_lama), int(harga_lama * 1.5) + 500,
                                   max(default, int(harga_lama)), step=500)
            turun = c2.slider("Perkiraan penurunan volume (%)", 0, 50, 10)

            untung_baru = harga_baru - hpp
            laba_lama = untung_lama * vol
            laba_baru = untung_baru * vol * (1 - turun / 100)
            batas = (1 - untung_lama / untung_baru) * 100 if untung_baru > 0 and untung_lama > 0 else (100.0 if untung_baru > 0 else 0.0)

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("HPP per porsi", rp(hpp), border=True)
            m2.metric("Untung per porsi", rp(untung_baru), f"{untung_baru - untung_lama:+,.0f}".replace(",", ".") + " Rp", border=True)
            m3.metric("Batas aman turun volume", f"{max(batas, 0):.0f}%", border=True,
                      help="Selama volume turun tidak melebihi angka ini, laba total tidak lebih rendah dari harga lama.")
            m4.metric("Laba bulanan", rp(laba_baru), f"{laba_baru - laba_lama:+,.0f}".replace(",", ".") + " Rp", border=True)

            if untung_baru <= 0:
                st.error("Pada harga ini setiap porsi rugi. Naikkan harga atau turunkan HPP.")
            elif turun <= batas:
                st.success(f"Aman: dengan penurunan volume {turun}%, laba bulanan tetap sama atau lebih tinggi dari harga lama.")
            else:
                st.warning(f"Berisiko: penurunan volume {turun}% melewati batas aman {batas:.0f}%, laba bulanan lebih rendah dari harga lama.")

            xs = list(range(0, 51))
            fig = go.Figure()
            fig.add_scatter(x=xs, y=[untung_baru * vol * (1 - x / 100) for x in xs], name=f"Harga {rp(harga_baru)}",
                            line=dict(color=GREEN, width=3))
            fig.add_hline(y=laba_lama, line_dash="dash", line_color=NAVY, annotation_text=f"Laba harga lama {rp(laba_lama)}")
            fig.update_layout(title="Laba bulanan menurut penurunan volume", xaxis_title="Penurunan volume (%)", yaxis_title="Rp per bulan")
            st.plotly_chart(tata(fig, 360), width="stretch")
            st.caption("Naikkan harga bertahap dan amati volume 1-2 minggu sebelum menaikkan lagi.")

# ---- Paket (bundling)
with tab_paket:
    st.subheader("Paket / bundling")
    st.caption("Gabungkan hingga 3 produk dalam satu paket, tentukan harga paket, dan cek apakah margin masih sehat.")
    paket_in = st.data_editor(
        dasar["paket"], num_rows="dynamic", hide_index=True, width="stretch", key=f"ed_paket_{v}",
        column_config={
            "Nama paket": st.column_config.TextColumn("Nama paket", required=True),
            "Produk 1": st.column_config.SelectboxColumn("Produk 1", options=nama_produk),
            "Jml 1": st.column_config.NumberColumn("Jml", min_value=0, step=1, format="%d"),
            "Produk 2": st.column_config.SelectboxColumn("Produk 2", options=nama_produk),
            "Jml 2": st.column_config.NumberColumn("Jml", min_value=0, step=1, format="%d"),
            "Produk 3": st.column_config.SelectboxColumn("Produk 3", options=nama_produk),
            "Jml 3": st.column_config.NumberColumn("Jml", min_value=0, step=1, format="%d"),
            "Harga paket (Rp)": st.column_config.NumberColumn(min_value=0, step=500, format="%d"),
        },
    )
    tabel_k = hitung_paket(paket_in, tabel_p, target_margin)
    if tabel_k.empty:
        st.info("Tambahkan paket pada tabel di atas. Produk diambil dari tab Kalkulator HPP.")
    else:
        st.dataframe(
            tabel_k[["Paket", "Isi", "Harga normal", "Harga paket", "Diskon", "HPP", "Untung", "Margin", "Harga minimum"]],
            hide_index=True, width="stretch",
            column_config={
                "Harga normal": st.column_config.NumberColumn(format="Rp%d", help="Jumlah harga jual bila dibeli satuan"),
                "Harga paket": st.column_config.NumberColumn(format="Rp%d"),
                "Diskon": st.column_config.NumberColumn(format="percent"),
                "HPP": st.column_config.NumberColumn(format="Rp%d"),
                "Untung": st.column_config.NumberColumn(format="Rp%d"),
                "Margin": st.column_config.ProgressColumn(min_value=0, max_value=1, format="percent"),
                "Harga minimum": st.column_config.NumberColumn(format="Rp%d", help=f"Harga terendah agar margin mencapai target {target_margin}%"),
            },
        )
        for _, r in tabel_k.iterrows():
            if r["Harga paket"] <= 0:
                continue
            if r["Untung"] <= 0:
                st.error(f"**{r['Paket']}** rugi: harga paket {rp(r['Harga paket'])} di bawah HPP {rp(r['HPP'])}.")
            elif r["Margin"] * 100 < target_margin:
                st.warning(f"**{r['Paket']}**: margin {r['Margin'] * 100:.0f}% di bawah target {target_margin}%. "
                           f"Naikkan harga paket minimal ke {rp(np.ceil(r['Harga minimum'] / 500) * 500)} atau kurangi diskon.")
            else:
                st.success(f"**{r['Paket']}**: margin {r['Margin'] * 100:.0f}% memenuhi target.")

# ---- Catatan harian
with tab_harian:
    st.subheader("Catatan harian (6 kolom)")
    st.caption("Isi setiap hari: tanggal, produk, porsi terjual, porsi batal/gagal, pemasukan, dan pengeluaran. Klik + di bawah tabel untuk menambah baris.")
    harian_in = st.data_editor(
        dasar["harian"], num_rows="dynamic", hide_index=True, width="stretch", key=f"ed_harian_{v}",
        column_config={
            "Tanggal": st.column_config.DateColumn("Tanggal", format="DD/MM/YYYY", required=True),
            "Produk": st.column_config.SelectboxColumn("Produk", options=nama_produk),
            "Porsi terjual": st.column_config.NumberColumn(min_value=0, step=1, format="%d"),
            "Porsi batal/gagal": st.column_config.NumberColumn(min_value=0, step=1, format="%d",
                                                               help="Pesanan batal, salah buat, atau bahan terbuang"),
            "Pemasukan (Rp)": st.column_config.NumberColumn(min_value=0, step=1000, format="%d"),
            "Pengeluaran (Rp)": st.column_config.NumberColumn(min_value=0, step=1000, format="%d"),
        },
    )
    h = rapikan_harian(harian_in)
    if h.empty:
        st.info("Belum ada catatan. Tambahkan baris pertama pada tabel di atas.")
    else:
        harian_agg = h.groupby(h["Tanggal"].dt.date)[["Pemasukan (Rp)", "Pengeluaran (Rp)", "Laba"]].sum()
        fig = go.Figure()
        fig.add_bar(x=harian_agg.index, y=harian_agg["Laba"], name="Laba harian",
                    marker_color=[GREEN if x >= 0 else RED for x in harian_agg["Laba"]])
        fig.update_layout(title="Laba harian (pemasukan - pengeluaran)", yaxis_title="Rp")
        st.plotly_chart(tata(fig, 300), width="stretch")

# ---- Stok bahan
with tab_stok:
    st.subheader("Stok bahan")
    st.caption("Isi stok saat ini dengan satuan yang sama seperti di Kalkulator HPP. Pemakaian per hari dihitung dari "
               "pemakaian per porsi x volume bulanan / 30.")
    stok_in = st.data_editor(
        dasar["stok"], num_rows="dynamic", hide_index=True, width="stretch", key=f"ed_stok_{v}",
        column_config={
            "Bahan": st.column_config.TextColumn("Bahan", required=True),
            "Satuan": st.column_config.TextColumn("Satuan"),
            "Stok sekarang": st.column_config.NumberColumn(min_value=0, step=100, format="%d"),
            "Stok minimum": st.column_config.NumberColumn(min_value=0, step=100, format="%d", help="Batas stok untuk beli lagi"),
        },
    )
    ada_bahan = {str(x).strip().lower() for x in stok_in["Bahan"].dropna()}
    baru = bahan_in.dropna(subset=["Bahan"]).drop_duplicates(subset=["Bahan"])
    baru = baru[~baru["Bahan"].astype(str).str.strip().str.lower().isin(ada_bahan) & (baru["Bahan"].astype(str).str.strip() != "")]
    if not baru.empty and st.button(f"➕ Tambahkan {len(baru)} bahan dari Kalkulator HPP"):
        tambah = pd.DataFrame({"Bahan": baru["Bahan"].astype(str).str.strip().values, "Satuan": baru["Satuan"].values,
                               "Stok sekarang": 0.0, "Stok minimum": 0.0})
        st.session_state.dasar = {"bahan": bahan_in, "produk": produk_in, "harian": harian_in, "paket": paket_in,
                                  "stok": pd.concat([stok_in, tambah], ignore_index=True)}
        st.session_state.versi += 1
        st.rerun()

    tabel_s = hitung_stok(bahan_in, produk_in, stok_in, batas_stok)
    if tabel_s.empty:
        st.info("Tambahkan bahan pada tabel di atas, atau klik tombol untuk mengambilnya dari Kalkulator HPP.")
    else:
        st.dataframe(
            tabel_s[["Bahan", "Satuan", "Stok sekarang", "Pakai per hari", "Sisa hari", "Perlu beli (7 hari)", "Status"]],
            hide_index=True, width="stretch",
            column_config={
                "Stok sekarang": st.column_config.NumberColumn(format="%d"),
                "Pakai per hari": st.column_config.NumberColumn(format="%.0f"),
                "Sisa hari": st.column_config.NumberColumn(format="%.1f"),
                "Perlu beli (7 hari)": st.column_config.NumberColumn(format="%d", help="Jumlah yang perlu dibeli agar stok cukup 7 hari"),
            },
        )
        belanja = tabel_s[tabel_s["Status"] != "🟢 Aman"].sort_values("Sisa hari")
        if belanja.empty:
            st.success("Semua stok aman untuk beberapa hari ke depan.")
        else:
            st.markdown("**Daftar belanja:** " + "; ".join(
                f"{r['Bahan']} ({r['Perlu beli (7 hari)']:,.0f} {r['Satuan'] or ''})".replace(",", ".") for _, r in belanja.iterrows()))

# ---- Dasbor ringkasan
with tab_dasbor:
    h = rapikan_harian(harian_in)
    if h.empty and tabel_p.empty:
        st.info("Mulai dari tab **Kalkulator HPP** untuk mengisi produk dan bahan, lalu catat penjualan di **Catatan Harian**.")
    else:
        if not h.empty:
            masuk = h["Pemasukan (Rp)"].sum()
            keluar = h["Pengeluaran (Rp)"].sum()
            laba = masuk - keluar
            terjual = h["Porsi terjual"].sum()
            batal = h["Porsi batal/gagal"].sum()
            pct_batal = batal / (terjual + batal) * 100 if (terjual + batal) > 0 else 0
            hari = h["Tanggal"].dt.date.nunique()
            st.caption(f"Berdasarkan catatan {hari} hari ({h['Tanggal'].min():%d/%m/%Y} - {h['Tanggal'].max():%d/%m/%Y}).")
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Pemasukan", rp(masuk), border=True)
            k2.metric("Pengeluaran", rp(keluar), border=True)
            k3.metric("Laba", rp(laba), f"margin {laba / masuk * 100:.0f}%" if masuk > 0 else None, delta_color="off", border=True)
            k4.metric("Porsi batal/gagal", f"{pct_batal:.1f}%", f"{batal:.0f} dari {terjual + batal:.0f} porsi", delta_color="off", border=True)

        kiri, kanan = st.columns(2)
        if not tabel_p.empty:
            with kiri:
                warna = [GREEN if m * 100 >= target_margin else RED for m in tabel_p["Margin"]]
                fig = go.Figure(go.Bar(x=tabel_p["Produk"], y=tabel_p["Margin"] * 100, marker_color=warna,
                                       text=[f"{m * 100:.0f}%" for m in tabel_p["Margin"]], textposition="outside"))
                fig.add_hline(y=target_margin, line_dash="dash", line_color=NAVY, annotation_text=f"Target {target_margin}%")
                fig.update_layout(title="Margin untung per porsi", yaxis_title="%")
                st.plotly_chart(tata(fig), width="stretch")
        konsen = konsentrasi_pemasok(tabel_b, tabel_p)
        if not konsen.empty:
            with kanan:
                fig = go.Figure(go.Pie(labels=konsen.index, values=konsen.values, hole=0.55, sort=False,
                                       marker=dict(colors=[NAVY, GREEN, SAGE, AMBER, RED, "#94A3B8"] * 3),
                                       textinfo="label+percent"))
                fig.update_layout(title="Biaya bahan per pemasok", showlegend=False)
                st.plotly_chart(tata(fig), width="stretch")

        st.subheader("Peringatan kebocoran laba")
        ada = False
        for _, r in tabel_p.iterrows():
            if r["Harga jual (Rp)"] > 0 and r["Margin"] * 100 < target_margin:
                ada = True
                st.error(f"**{r['Produk']}**: margin {r['Margin'] * 100:.0f}% di bawah target {target_margin}%. "
                         f"Coba uji harga di tab Uji Harga atau tekan biaya bahan.")
            if r["Untung per porsi"] <= 0 and r["Harga jual (Rp)"] > 0:
                ada = True
                st.error(f"**{r['Produk']}**: setiap porsi rugi (HPP {rp(r['HPP'])} lebih tinggi dari harga jual).")
        if not konsen.empty and konsen.iloc[0] > BATAS_PEMASOK:
            ada = True
            st.warning(f"**{konsen.index[0]}** memasok {konsen.iloc[0]:.0f}% biaya bahan. Siapkan pemasok cadangan agar tidak bergantung pada satu pihak.")
        if not h.empty and pct_batal > BATAS_BATAL:
            ada = True
            st.warning(f"Porsi batal/gagal {pct_batal:.1f}% melebihi {BATAS_BATAL:.0f}%. Cek takaran baku, konfirmasi pesanan sebelum produksi, dan uang muka untuk pre-order.")
        if not h.empty and (h.groupby(h["Tanggal"].dt.date)["Laba"].sum() < 0).any():
            ada = True
            n = int((h.groupby(h["Tanggal"].dt.date)["Laba"].sum() < 0).sum())
            st.warning(f"Ada {n} hari dengan pengeluaran lebih besar dari pemasukan. Periksa hari-hari tersebut di Catatan Harian.")
        if not tabel_k.empty:
            for _, r in tabel_k.iterrows():
                if r["Harga paket"] > 0 and r["Margin"] * 100 < target_margin:
                    ada = True
                    st.warning(f"Paket **{r['Paket']}**: margin {r['Margin'] * 100:.0f}% di bawah target. Cek tab Paket.")
        if not tabel_s.empty:
            kritis = tabel_s[tabel_s["Status"] == "🔴 Beli sekarang"]
            if not kritis.empty:
                ada = True
                st.error("**Stok hampir habis:** " + ", ".join(
                    f"{r['Bahan']} ({'-' if pd.isna(r['Sisa hari']) else format(r['Sisa hari'], '.1f') + ' hari'})"
                    for _, r in kritis.iterrows()) + ". Lihat tab Stok Bahan.")
        if not ada:
            st.success("Tidak ada peringatan. Margin, pemasok, dan porsi batal berada dalam batas yang ditetapkan.")

# ---- Panduan
with tab_panduan:
    st.subheader("Cara memakai dasbor ini")
    st.markdown(
        """
1. **Kalkulator HPP**: isi daftar produk, lalu bahan per porsi. Dasbor menghitung HPP, untung, dan margin otomatis.
2. **Uji Harga**: pilih produk, geser harga baru dan perkiraan penurunan volume. Perhatikan *batas aman* penurunan volume.
3. **Paket**: gabungkan produk jadi paket dan cek apakah diskonnya masih menyisakan margin sehat. Kolom *Harga minimum* menunjukkan harga terendah yang aman.
4. **Catatan Harian**: catat 6 kolom setiap hari. Semakin rutin, semakin akurat peringatan di tab Dasbor.
5. **Stok Bahan**: isi stok sekarang. Dasbor menghitung sisa hari dan membuat daftar belanja otomatis.
6. **Dasbor**: lihat ringkasan laba, margin tiap produk, ketergantungan pada pemasok, dan semua peringatan.

**Menyimpan data.** Dasbor ini tidak menyimpan data di internet. Di menu samping, klik **Unduh data** setelah selesai, dan **Muat data** untuk melanjutkan di lain waktu. Jika halaman ditutup tanpa mengunduh, isian akan hilang.

**Istilah.** HPP = harga pokok penjualan, yaitu semua biaya untuk membuat 1 porsi. Margin = untung per porsi dibagi harga jual.
        """
    )
    st.markdown('<div class="callout">Dasbor ini disediakan oleh <b>Bibit Data</b> (konsultasi bisnis dan data untuk UMKM kuliner). '
                'Surel: bibitdata@gmail.com &nbsp;|&nbsp; WhatsApp: 085927512253 &nbsp;|&nbsp; TikTok: @bibit.data</div>',
                unsafe_allow_html=True)

# ---- Sidebar: simpan / muat (di akhir agar memakai data terbaru)
with st.sidebar:
    st.divider()
    st.markdown("#### Simpan & muat data")
    sekarang = {"bahan": bahan_in, "produk": produk_in, "harian": harian_in, "paket": paket_in, "stok": stok_in}
    st.download_button(
        "⬇️ Unduh data", ke_json(sekarang, nama_usaha, target_margin),
        file_name=f"data-{(nama_usaha.strip() or 'usaha').lower().replace(' ', '-')}-{date.today():%Y%m%d}.json",
        mime="application/json", width="stretch",
    )
    unggah = st.file_uploader("Muat data (file .json)", type="json", key=f"unggah_{v}")
    if unggah is not None:
        try:
            data, nama_baru, target_baru = dari_json(unggah.getvalue().decode("utf-8"))
        except Exception:
            st.error("File tidak bisa dibaca. Gunakan file .json hasil Unduh data dari dasbor ini.")
        else:
            st.session_state.dasar = data
            st.session_state.nama_usaha = nama_baru
            st.session_state.target_margin = min(max(target_baru, 10), 70)
            st.session_state.mode_contoh = False
            st.session_state.versi += 1
            st.rerun()
    c1, c2 = st.columns(2)
    if c1.button("Kosongkan data", width="stretch"):
        st.session_state.dasar = kosong()
        st.session_state.mode_contoh = False
        st.session_state.versi += 1
        st.rerun()
    if c2.button("Muat contoh", width="stretch"):
        st.session_state.dasar = contoh()
        st.session_state.mode_contoh = True
        st.session_state.versi += 1
        st.rerun()
    st.caption("Dibuat oleh Bibit Data · bibitdata@gmail.com")
