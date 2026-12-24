from pathlib import Path

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.recommender import ROOM_RULES, fit_scaler, load_catalog, recommend

ASSETS_DIR = Path(__file__).resolve().parent / "assets" / "images"
COLORS = ["#5F7D8C", "#B08D7A", "#8E9B86"]

# Arti skor. Cek SR dan TR dengan definisi di dataset.
SCORES = {
    "WR": ("Water Resistance (tahan air)", "Seberapa kuat menahan air dan lembap."),
    "M": ("Maintenance (kemudahan perawatan)", "Seberapa mudah dibersihkan dan dirawat."),
    "D": ("Durability (daya tahan)", "Seberapa awet untuk pemakaian jangka panjang."),
    "SR": ("Slip Resistance (tidak licin)", "Seberapa aman dipijak agar tidak terpeleset."),
    "TR": ("Traffic Resistance (tahan beban)", "Seberapa kuat menahan lalu lintas padat dan beban berat."),
}

# Draf penjelasan skor M: sesuaikan dengan kriteria tim.
M_LEVELS = [
    (9, "Sangat mudah", "Cukup disapu dan dipel rutin."),
    (7, "Mudah", "Pembersihan rutin, sesekali perlu perhatian khusus."),
    (5, "Sedang", "Perlu pembersih yang sesuai dan noda cepat dilap."),
    (1, "Perlu perhatian", "Butuh perawatan berkala agar tetap bagus."),
]

st.set_page_config(page_title="Sistem Rekomendasi Material Lantai", page_icon="🏗️", layout="centered")

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;800&display=swap');
    html, body, h1, h2, h3, p, label, button, input { font-family: 'Plus Jakarta Sans', sans-serif !important; }
    .block-container { max-width: 820px; padding-top: 3rem; }
    h1 { font-size: 2rem !important; font-weight: 800 !important; letter-spacing: -0.02em; }
    .price { font-size: 2.4rem; font-weight: 800; color: #4F6D7A; line-height: 1.2; }
    html { scroll-behavior: smooth; }
    .hero { background: #4F6D7A; color: #F1EFEB; padding: 2.5rem 2rem; border-radius: 16px; }
    .hero h1 { color: #F1EFEB; }
    .nav { display: flex; flex-wrap: wrap; gap: 1.5rem; margin: 1rem 0 2rem; }
    .nav a { color: #3A3D40 !important; font-weight: 600; text-decoration: none; }
    .nav a:hover { text-decoration: underline; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def get_data():
    df = load_catalog()
    return df, fit_scaler(df)


def rupiah(value) -> str:
    return f"Rp{int(value):,}".replace(",", ".")


def find_local_image(name: str) -> Path | None:
    slug = name.lower().replace("(", "").replace(")", "").replace("/", "_").replace(" ", "_")
    for ext in [".jpg", ".jpeg", ".png", ".webp"]:
        path = ASSETS_DIR / f"{slug}{ext}"
        if path.exists():
            return path
    return None


def budget_note(total, budget) -> str:
    diff = int(total - budget)
    if diff > 0:
        return f":orange[{rupiah(diff)} di atas budget]"
    if diff < 0:
        return f":green[Hemat {rupiah(-diff)} dari budget]"
    return ":green[Pas dengan budget]"


def m_level(score):
    return next((lv for lv in M_LEVELS if score >= lv[0]), M_LEVELS[-1])


def score_bars(row):
    for key, label in [("M", "Kemudahan perawatan"), ("D", "Durabilitas"), ("WR", "Tahan air")]:
        st.progress(float(row[key]) / 10, text=f"{label}: {row[key]:g}/10")
    _, name, meaning = m_level(row["M"])
    st.info(f"**Perawatan {name.lower()}.** {meaning}")


def pros_cons(row):
    left, right = st.columns(2)
    with left:
        st.markdown("**Kelebihan**")
        st.markdown("\n".join(f"- {p}" for p in row["Pros"]))
    with right:
        st.markdown("**Kekurangan**")
        st.markdown("\n".join(f"- {c}" for c in row["Cons"]))


def show_guide():
    st.header("Panduan skor", anchor="panduan")
    st.write("Skor 1–10, semakin tinggi semakin baik.")
    st.markdown("\n".join(f"- **{code}**, {name}: {desc}" for code, (name, desc) in SCORES.items()))
    st.markdown("**Tingkat kemudahan perawatan (M)**")
    st.table({
        "Skor": ["9–10", "7–8", "5–6", "1–4"],
        "Tingkat": [lv[1] for lv in M_LEVELS],
        "Artinya": [lv[2] for lv in M_LEVELS],
    })


def show_catalog():
    st.header("Katalog material", anchor="katalog")
    query = st.text_input("Cari material", placeholder="Ketik nama material")
    data = df[df["Nama_Material"].str.contains(query, case=False, regex=False)]
    st.dataframe(
        data[["Nama_Material", "Kategori", "Status_Ekonomi", "Range_Harga_Ref",
              "Total_Biaya_m2", "WR", "M", "D", "SR", "TR", "Indoor_Outdoor"]],
        use_container_width=True, hide_index=True,
    )


df, scaler = get_data()

with st.sidebar:
    st.header("Kebutuhanmu")
    ruangan = st.selectbox("Ruangan", list(ROOM_RULES.keys()), index=1)
    budget_m2 = st.slider("Budget per m² (Rp)", 100_000, 2_000_000, 450_000, 25_000)
    luas_m2 = st.number_input("Luas ruangan (m²)", 1.0, 500.0, 16.0, 1.0)
    priority = st.radio("Prioritas", ["Paling pas budget", "Paling hemat"])
    with st.expander("Pengaturan lanjutan"):
        min_d = st.slider("Durabilitas minimal", 1, 10, 8)
        toleransi = st.slider("Toleransi di atas budget (%)", 0, 20, 10, 5)
        weight_harga = st.slider("Bobot harga vs perawatan", 1.0, 5.0, 3.0, 0.5)
    st.caption(f"Aturan {ruangan}: {ROOM_RULES[ruangan]}")

st.markdown(
    f"""
    <div class="hero" id="beranda">
      <h1>Sistem Rekomendasi Material Lantai Berbasis Budget</h1>
      <p>Selamat datang! Temukan material lantai yang sesuai ruangan dan budgetmu
      dari {len(df)} pilihan. Isi kebutuhanmu di panel samping, lalu lihat hasilnya.</p>
    </div>
    <div class="nav">
      <a href="#rekomendasi" target="_self">Rekomendasi</a>
      <a href="#perbandingan" target="_self">Perbandingan</a>
      <a href="#panduan" target="_self">Panduan skor</a>
      <a href="#katalog" target="_self">Katalog</a>
    </div>
    """,
    unsafe_allow_html=True,
)

recs, meta = recommend(
    df=df,
    scaler=scaler,
    budget_m2=budget_m2,
    ruangan=ruangan,
    min_durabilitas=min_d,
    luas_m2=luas_m2,
    toleransi_persen=toleransi / 100,
    weight_harga=weight_harga,
    mode="best_value" if priority == "Paling hemat" else "budget_match",
    top_k=3,
)

st.header("Rekomendasi untukmu", anchor="rekomendasi")

if recs.empty:
    st.warning(
        "Belum ada material yang cocok. Naikkan budget atau toleransi, "
        "atau turunkan durabilitas minimal."
    )
    show_guide()
    show_catalog()
    st.stop()

# Pick a recommendation to inspect
names = list(recs["Nama_Material"])
choice = st.radio(
    "Klik untuk melihat tiap rekomendasi",
    names,
    horizontal=True,
    format_func=lambda n: f"{names.index(n) + 1}. {n}",
)
row = recs.iloc[names.index(choice)]
with st.container(border=True):
    image = find_local_image(choice) # type: ignore
    if image:
        st.image(str(image), use_container_width=True)
    st.subheader(choice)
    st.caption("Paling cocok" if choice == names[0] else "Alternatif")
    st.write(row["Deskripsi"])
    left, right = st.columns(2)
    with left:
        st.markdown(f"<div class='price'>{rupiah(row['Total_Biaya_m2'])}</div>", unsafe_allow_html=True)
        st.markdown(f"per m², {budget_note(row['Total_Biaya_m2'], budget_m2)}")
    with right:
        st.markdown(f"<div class='price'>{rupiah(row['Total_Ruangan'])}</div>", unsafe_allow_html=True)
        st.markdown(f"total untuk {luas_m2:g} m²")
    st.caption(
        f"Per m²: material {rupiah(row['Harga_Material'])}, "
        f"jasa {rupiah(row['Biaya_Jasa'])}, perekat {rupiah(row['Biaya_Perekat'])}"
    )
    score_bars(row)
    pros_cons(row)

# Details
st.header("Perbandingan", anchor="perbandingan")
tab_cost, tab_score, tab_knn = st.tabs(["Biaya", "Skor fisik", "Peta KNN"])

with tab_cost:
    costs = recs.rename(
        columns={"Harga_Material": "Material", "Biaya_Jasa": "Jasa", "Biaya_Perekat": "Perekat"}
    )
    fig = px.bar(
        costs, x="Nama_Material", y=["Material", "Jasa", "Perekat"],
        color_discrete_sequence=COLORS,
        labels={"Nama_Material": "", "value": "Rupiah per m²", "variable": ""},
    )
    fig.update_traces(width=0.45)
    fig.add_hline(y=budget_m2, line_dash="dash", line_color="#3A3D40", annotation_text="Budget")
    st.plotly_chart(fig, use_container_width=True)

with tab_score:
    metrics = ["WR", "M", "D", "SR", "TR"]
    fig = go.Figure()
    for color, (_, row) in zip(COLORS, recs.iterrows()):
        fig.add_trace(go.Scatterpolar(
            r=[row[m] for m in metrics + metrics[:1]], theta=metrics + metrics[:1],
            name=row["Nama_Material"], line_color=color,
        ))
    fig.update_layout(polar=dict(radialaxis=dict(range=[0, 10])), showlegend=True)
    st.plotly_chart(fig, use_container_width=True)

with tab_knn:
    st.caption(
        f"Filter aturan meloloskan {meta['kandidat_count']} dari {len(df)} material, "
        "lalu Weighted KNN mengurutkannya berdasarkan biaya dan kemudahan perawatan."
    )
    plot_df = df.copy()
    plot_df["Status"] = plot_df["Nama_Material"].isin(recs["Nama_Material"]).map(
        {True: "Rekomendasi", False: "Lainnya"}
    )
    fig = px.scatter(
        plot_df, x="Total_Biaya_m2", y="M", color="Status", hover_name="Nama_Material",
        color_discrete_map={"Rekomendasi": "#4F6D7A", "Lainnya": "#C9C6C1"},
        labels={"Total_Biaya_m2": "Biaya per m²", "M": "Kemudahan perawatan", "Status": ""},
    )
    fig.add_trace(go.Scatter(
        x=[meta["target_harga"]], y=[10], mode="markers", name="Target",
        marker=dict(size=14, color="#B08D7A", symbol="star"),
    ))
    fig.add_vline(x=meta["batas_atas"], line_dash="dot", annotation_text="Batas toleransi")
    st.plotly_chart(fig, use_container_width=True)

show_guide()
show_catalog()

st.caption(
    "Harga memakai nilai tengah rentang referensi. Skor fisik (1–10) adalah "
    "kurasi internal tim, bukan hasil uji laboratorium."
)