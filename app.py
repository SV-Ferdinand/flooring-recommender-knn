from pathlib import Path

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.recommender import ROOM_RULES, fit_scaler, load_catalog, recommend

ASSETS_DIR = Path(__file__).resolve().parent / "assets" / "images"
COLORS = ["#A4553A", "#5A3E2B", "#7C8A6E"]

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

st.set_page_config(page_title="Sistem Rekomendasi Material Lantai", page_icon="🏗️", layout="wide")

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;800&display=swap');
    html, body, h1, h2, h3, p, label, button, input { font-family: 'Plus Jakarta Sans', sans-serif !important; }
    .block-container { max-width: 1100px; padding-top: 3rem; }
    h1 { font-size: 2rem !important; font-weight: 800 !important; letter-spacing: -0.02em; }
    .price { font-size: 2.4rem; font-weight: 800; color: #A4553A; line-height: 1.2; }
    html { scroll-behavior: smooth; }
    .hero { background: #A4553A; color: #F1EFEB; padding: 2.5rem 2rem; border-radius: 16px; }
    .hero h1 { color: #F1EFEB; }
    .nav { display: flex; flex-wrap: wrap; gap: 1.5rem; margin: 1rem 0 2rem; }
    .nav a { color: #3A3D40 !important; font-weight: 600; text-decoration: none; }
    .nav a:hover { text-decoration: underline; }
    .hero { background: linear-gradient(135deg, #5A3E2B, #A4553A) !important; }
    div[data-testid="stVerticalBlockBorderWrapper"] { transition: transform .2s, box-shadow .2s; }
    div[data-testid="stVerticalBlockBorderWrapper"]:hover { box-shadow: 0 6px 18px rgba(90,62,43,.14); }
    .stButton button { min-height: 44px; border-radius: 10px; }
    .st-key-page [role="radiogroup"] { gap: .5rem; flex-wrap: wrap; }
    .st-key-page label { border: 1px solid #A4553A; border-radius: 999px; padding: .5rem 1rem; margin: 0; }
    .st-key-page label:has(input:checked) { background: #A4553A; }
    .st-key-page label:has(input:checked) p { color: #FFF8EF; }
    .st-key-page label > div:first-child { display: none; }
    @media (max-width: 640px) {
      .block-container { padding: 3rem 1rem 2rem; }
      .hero { padding: 1.25rem; }
      h1 { font-size: 1.4rem !important; }
      div[data-testid="stImage"] img { width: 100%; }
    }
    .hero { margin-bottom: 1.5rem; }
    .st-key-page label div:has(> div:empty):not(:has(p)) { display: none; }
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


def show_guide():
    st.header("Panduan skor")
    st.write("Skor 1–10, makin tinggi makin baik.")
    st.markdown("\n".join(f"- **{code}**, {name}: {desc}" for code, (name, desc) in SCORES.items()))
    st.markdown("**Tingkat kemudahan perawatan (M)**")
    st.table({
        "Skor": ["9–10", "7–8", "5–6", "1–4"],
        "Tingkat": [lv[1] for lv in M_LEVELS],
        "Artinya": [lv[2] for lv in M_LEVELS],
    })


def go_to(page, room_id=None):
    st.session_state.page = page
    if room_id is not None:
        st.session_state.active = room_id


def add_room():
    s = st.session_state
    s.rooms.append({"id": s.next_id, "func": s.new_func, "area": s.new_area, "pick": None})
    s.next_id += 1


def remove_room(room_id):
    st.session_state.rooms = [r for r in st.session_state.rooms if r["id"] != room_id]


def choose(room, item):
    room["pick"] = item
    st.toast(f"{item['name']} ditambahkan ke {room['func']}")
    go_to("Rencana")


df, scaler = get_data()
functions = list(ROOM_RULES.keys())
state = st.session_state
state.setdefault("rooms", [{"id": 1, "func": functions[min(1, len(functions) - 1)], "area": 16.0, "pick": None}])
for key, default in {
    "next_id": 2, "active": 1, "page": "Rencana", "budget": 450_000, "min_d": 8,
    "tolerance": 10, "weight": 3.0, "priority": "Paling pas budget", "search": "",
}.items():
    state.setdefault(key, default)
    state[key] = state[key]  # keep filter values when switching pages


def plan_page():
    total = sum(r["pick"]["price"] * r["area"] for r in state.rooms if r["pick"])
    done = sum(bool(r["pick"]) for r in state.rooms)
    left, right = st.columns(2)
    left.metric("Estimasi total proyek", rupiah(total))
    right.metric("Ruangan terisi", f"{done} dari {len(state.rooms)}")

    for room in state.rooms:
        pick, rid = room["pick"], room["id"]
        with st.container(border=True):
            st.markdown(f"**{room['func']}** · {room['area']:g} m²")
            if pick:
                st.markdown(f"### {pick['name']}")
                st.markdown(f"{rupiah(pick['price'])} /m² · Total **{rupiah(pick['price'] * room['area'])}**")
                st.progress(min(pick["price"] / state.budget, 1.0),
                            text=f"{pick['price'] / state.budget:.0%} dari budget per m²")
            else:
                st.caption("Belum ada material")
            st.button("Ganti material" if pick else "+ Pilih material", key=f"pick{rid}",
                      type="secondary" if pick else "primary", use_container_width=True,
                      on_click=go_to, args=("Pilih material", rid))
            st.button("Hapus ruangan", key=f"del{rid}", type="tertiary", on_click=remove_room, args=(rid,))

    st.divider()
    a, b, c = st.columns([2, 1, 1], vertical_alignment="bottom")
    a.selectbox("Tambah ruangan", functions, key="new_func")
    b.number_input("Luas (m²)", 1.0, 500.0, 9.0, 1.0, key="new_area")
    c.button("+ Tambah", on_click=add_room, use_container_width=True)


def picker_page():
    if not state.rooms:
        st.info("Tambahkan ruangan dulu di halaman Rencana.")
        return
    ids = [r["id"] for r in state.rooms]
    if state.active not in ids:
        state.active = ids[0]
    labels = {r["id"]: f"{r['func']} ({r['area']:g} m²)" for r in state.rooms}
    filters, results = st.columns([1, 3], gap="large")

    with filters:
        st.selectbox("Untuk ruangan",ids,format_func=lambda k: labels.get(k, str(k)),key="active",)
        room = next(r for r in state.rooms if r["id"] == state.active)
        st.caption(f"Aturan: {ROOM_RULES[room['func']]}")
        st.slider("Budget per m² (Rp)", 100_000, 2_000_000, step=25_000, key="budget")
        st.slider("Durabilitas minimal", 1, 10, key="min_d")
        st.radio("Urutkan", ["Paling pas budget", "Paling hemat"], key="priority")
        with st.expander("Lanjutan"):
            st.slider("Toleransi (%)", 0, 20, step=5, key="tolerance")
            st.slider("Bobot harga vs perawatan", 1.0, 5.0, step=0.5, key="weight")

    recs, meta = recommend(
        df=df, scaler=scaler, budget_m2=state.budget, ruangan=room["func"],
        min_durabilitas=state.min_d, luas_m2=room["area"],
        toleransi_persen=state.tolerance / 100, weight_harga=state.weight,
        mode="best_value" if state.priority == "Paling hemat" else "budget_match",
        top_k=len(df),
    )

    with results:
        if recs.empty:
            st.warning("Belum ada yang cocok. Naikkan budget atau turunkan durabilitas.")
            return
        query = st.text_input("Cari", placeholder="Cari nama material", key="search")
        shown = recs[recs["Nama_Material"].str.contains(query, case=False, regex=False)]
        st.caption(f"{len(shown)} material cocok, diurutkan dari yang paling sesuai (KNN).")
        compare = []
        for _, row in shown.iterrows():
            name = row["Nama_Material"]
            with st.container(border=True):
                pic, info, price = st.columns([1, 3, 2], vertical_alignment="center")
                image = find_local_image(name)
                if image:
                    pic.image(str(image))
                info.markdown(f"**{name}**")
                info.caption(f"Perawatan {row['M']:g}/10 · Durabilitas {row['D']:g}/10 · Tahan air {row['WR']:g}/10")
                if info.checkbox("Bandingkan", key=f"cmp_{name}"):
                    compare.append(row)
                price.markdown(f"**{rupiah(row['Total_Biaya_m2'])}** /m²")
                price.caption(f"Total {rupiah(row['Total_Ruangan'])}")
                price.button("Tambah", key=f"add_{name}", type="primary", use_container_width=True, on_click=choose,
                             args=(room, {"name": name, "price": float(row["Total_Biaya_m2"])}))
                with st.expander("Detail"):
                    st.write(row["Deskripsi"])
                    good, bad = st.columns(2)
                    good.markdown("**Kelebihan**\n" + "".join(f"\n- {p}" for p in row["Pros"]))
                    bad.markdown("**Kekurangan**\n" + "".join(f"\n- {c}" for c in row["Cons"]))

        if len(compare) >= 2:
            st.subheader("Perbandingan")
            metrics = ["WR", "M", "D", "SR", "TR"]
            fig = go.Figure()
            for row in compare[:3]:
                fig.add_trace(go.Scatterpolar(
                    r=[row[m] for m in metrics + metrics[:1]],
                    theta=[SCORES[m][0].split(" (")[0] for m in metrics + metrics[:1]],
                    name=row["Nama_Material"],
                ))
            fig.update_layout(polar=dict(radialaxis=dict(range=[0, 10])), colorway=COLORS)
            st.plotly_chart(fig, use_container_width=True)

        with st.expander("Peta KNN"):
            fig = px.scatter(df, x="Total_Biaya_m2", y="M", hover_name="Nama_Material",
                             color_discrete_sequence=["#A4553A"],
                             labels={"Total_Biaya_m2": "Biaya per m²", "M": "Perawatan"})
            fig.add_vline(x=meta["target_harga"], line_dash="dash", annotation_text="Target")
            st.plotly_chart(fig, use_container_width=True)


def catalog_page():
    query = st.text_input("Cari material", placeholder="Ketik nama material")
    data = df[df["Nama_Material"].str.contains(query, case=False, regex=False)]
    st.dataframe(
        data[["Nama_Material", "Kategori", "Status_Ekonomi", "Range_Harga_Ref",
              "Total_Biaya_m2", "WR", "M", "D", "SR", "TR", "Indoor_Outdoor"]],
        use_container_width=True, hide_index=True,
    )


st.markdown(
    "<div class='hero'><h1>Sistem Rekomendasi Material Lantai Berbasis Budget</h1>"
    "<p>Tambah ruangan, pilih material, lihat total biayanya.</p></div>",
    unsafe_allow_html=True,
)
st.radio("Menu", ["Rencana", "Pilih material", "Katalog", "Panduan skor"],
         key="page", horizontal=True, label_visibility="collapsed")
st.divider()
{"Rencana": plan_page, "Pilih material": picker_page,
 "Katalog": catalog_page, "Panduan skor": show_guide}[state.page]()
st.caption("Harga memakai nilai tengah rentang referensi. Skor 1–10 adalah kurasi internal tim.")