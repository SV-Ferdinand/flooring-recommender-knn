from pathlib import Path

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.recommender import ROOM_RULES, fit_scaler, load_catalog, recommend

ASSETS_DIR = Path(__file__).resolve().parent / "assets" / "images"
COLORS = ["#2F4B3C", "#A4553A", "#B08D57"]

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

st.set_page_config(page_title="Lantai per meter: rekomendasi material", page_icon="🧱", layout="wide")
st.markdown(f"<style>{(ASSETS_DIR.parent / 'style.css').read_text()}</style>", unsafe_allow_html=True)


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
    "next_id": 2, "active": 1, "page": "Beranda", "budget": 450_000, "min_d": 8,
    "tolerance": 10, "weight": 3.0, "priority": "Paling pas budget", "search": "",
    "compare": [], "catalog_query": "", "cat": "Semua", "sort": "Nama",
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
                      type="secondary" if pick else "primary",
                      on_click=go_to, args=("Rekomendasi", rid))
            st.button("Hapus ruangan", key=f"del{rid}", type="tertiary", on_click=remove_room, args=(rid,))

    st.divider()
    a, b, c = st.columns([2, 1, 1], vertical_alignment="bottom")
    a.selectbox("Tambah ruangan", functions, key="new_func")
    b.number_input("Luas (m²)", 1.0, 500.0, 9.0, 1.0, key="new_area")
    c.button("+ Tambah", on_click=add_room)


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
        with st.expander("Pengaturan lanjutan"):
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
        for i, row in shown.iterrows():
            name = row["Nama_Material"]
            with st.container(border=True):
                pic, info = st.columns([2, 3] if i == 0 else [1, 4], vertical_alignment="center")
                texture(pic, name)
                info.markdown(f"### {name}" if i == 0 else f"**{name}**")
                gap = state.budget - row["Total_Biaya_m2"]
                fit = f"{rupiah(gap)} di bawah budget" if gap >= 0 else f"{rupiah(-gap)} di atas budget (dalam toleransi)"
                info.markdown(f"Peringkat {i + 1} · **{rupiah(row['Total_Biaya_m2'])}** /m² · {fit}")
                info.caption(f"{room['area']:g} m²: {rupiah(row['Total_Ruangan'])} · Jarak Euclidean {row['Jarak_Euclidean']:.3f}")
                x, y = info.columns(2)
                x.button("Tambah ke rencana", key=f"add_{name}", type="primary" if i == 0 else "secondary",
                         on_click=choose, args=(room, {"name": name, "price": float(row["Total_Biaya_m2"])}))
                y.button("Bandingkan", key=f"c_{name}", on_click=add_compare, args=(name,))
                with st.expander("Rincian"):
                    st.write(row["Deskripsi"])
                    st.write(cost_line(row))
                    good, bad = st.columns(2)
                    good.markdown("**Kelebihan**\n" + "".join(f"\n- {p}" for p in row["Pros"]))
                    bad.markdown("**Kekurangan**\n" + "".join(f"\n- {c}" for c in row["Cons"]))

        with st.expander("Peta KNN"):
            fig = px.scatter(df, x="Total_Biaya_m2", y="M", hover_name="Nama_Material",
                             color_discrete_sequence=["#A4553A"],
                             labels={"Total_Biaya_m2": "Biaya per m²", "M": "Perawatan"})
            fig.add_vline(x=meta["target_harga"], line_dash="dash", annotation_text="Target")
            st.plotly_chart(fig)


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


def texture(slot, name):
    image = find_local_image(name)
    if image:
        slot.image(str(image))


def cost_line(row):
    return (f"Material {rupiah(row['Harga_Material'])} + jasa {rupiah(row['Biaya_Jasa'])} "
            f"+ perekat {rupiah(row['Biaya_Perekat'])} per m²")


def add_compare(name):
    picked = state.compare
    if name in picked:
        st.toast(f"{name} sudah ada di perbandingan")
    elif len(picked) >= 3:
        st.toast("Maksimal 3 material. Hapus satu di halaman Bandingkan.")
    else:
        state.compare = picked + [name]
        st.toast(f"{name} siap dibandingkan ({len(state.compare)}/3)")


def grid(data, key, cols=3):
    for start in range(0, len(data), cols):
        for col, (_, row) in zip(st.columns(cols, gap="medium"), data.iloc[start:start + cols].iterrows()):
            name = row["Nama_Material"]
            texture(col, name)
            col.markdown(f"**{name}**  \n{row['Kategori']}  \n{rupiah(row['Total_Biaya_m2'])} /m² terpasang")
            with col.expander("Lihat detail"):
                st.write(row["Deskripsi"])
                st.write(cost_line(row))
                st.write(f"Rentang harga referensi: {row['Range_Harga_Ref']}")
                st.write(" · ".join(f"{c} {row[c]:g}" for c in SCORES))
                st.write(row["Indoor_Outdoor"])
            col.button("Bandingkan", key=f"{key}_{name}", on_click=add_compare, args=(name,))


def home_page():
    text, visual = st.columns([1, 1], gap="large", vertical_alignment="center")
    text.markdown("<h1>Temukan lantai yang pas untuk ruanganmu.</h1>", unsafe_allow_html=True)
    text.write("Jelajahi material, lihat biaya terpasangnya, dan dapatkan rekomendasi sesuai budget.")
    x, y = text.columns(2)
    x.button("Jelajahi material", type="primary", on_click=go_to, args=("Jelajahi",))
    y.button("Cari rekomendasi", on_click=go_to, args=("Rekomendasi",))
    texture(visual, "Parquet")
    visual.caption("Tekstur representatif: parket")
    st.header("Cara kerjanya")
    steps = [("1. Jelajahi", "Lihat material beserta harga dan skornya."),
             ("2. Dapatkan rekomendasi", "Isi ruangan, budget, dan durabilitas. KNN mengurutkan pilihan."),
             ("3. Bandingkan", "Sandingkan hingga tiga material.")]
    for col, (title, body) in zip(st.columns(3), steps):
        col.subheader(title)
        col.write(body)
    st.header("Pilihan dari katalog")
    grid(df[df["Nama_Material"].isin(["Porcelain Tile", "SPC Flooring", "Granite"])], "home")
    st.header("Mulai dari budgetmu")
    st.write("Rekomendasi disaring menurut kebutuhan ruangan, lalu diurutkan dari budget dan kemudahan perawatan.")
    st.button("Mulai rekomendasi", type="primary", on_click=go_to, args=("Rekomendasi",))


def catalog_page():
    st.header("Jelajahi material")
    a, b, c = st.columns([2, 1, 1])
    query = a.text_input("Cari material", key="catalog_query")
    cat = b.selectbox("Kategori", ["Semua"] + sorted(df["Kategori"].unique()), key="cat")
    order = c.selectbox("Urutkan", ["Nama", "Harga terendah", "Harga tertinggi", "Paling awet"], key="sort")
    data = df[df["Nama_Material"].str.contains(query, case=False, regex=False)]
    if cat != "Semua":
        data = data[data["Kategori"] == cat]
    col, asc = {"Nama": ("Nama_Material", True), "Harga terendah": ("Total_Biaya_m2", True),
                "Harga tertinggi": ("Total_Biaya_m2", False), "Paling awet": ("D", False)}[order]
    st.caption(f"{len(data)} material. Gambar adalah tekstur representatif, bukan foto produk.")
    if data.empty:
        st.info("Tidak ada yang cocok. Ubah kata kunci atau kategori.")
    grid(data.sort_values(col, ascending=asc), "cat")


def compare_page():
    st.header("Bandingkan material")
    names = st.multiselect("Pilih 2–3 material", sorted(df["Nama_Material"]), key="compare", max_selections=3)
    if len(names) < 2:
        st.info("Pilih minimal dua material untuk melihat perbedaannya.")
        return
    rows = df.set_index("Nama_Material").loc[names]
    for col, (name, row) in zip(st.columns(len(names)), rows.iterrows()):
        texture(col, name)
        col.subheader(name)
        low = " (termurah)" if row["Total_Biaya_m2"] == rows["Total_Biaya_m2"].min() else ""
        col.markdown(f"**{rupiah(row['Total_Biaya_m2'])}** /m²{low}")
        col.caption(cost_line(row))
        for code, (label, _) in SCORES.items():
            best = row[code] == rows[code].max() and rows[code].nunique() > 1
            col.markdown(f"{label.split(' (')[0]}: " + (f"**{row[code]:g} ▲**" if best else f"{row[code]:g}"))
        col.write(row["Indoor_Outdoor"])
        col.caption(row["Deskripsi"])
    st.caption("▲ skor tertinggi di antara pilihanmu.")
    codes = list(SCORES) + list(SCORES)[:1]
    fig = go.Figure([go.Scatterpolar(r=[row[m] for m in codes], theta=[SCORES[m][0].split(" (")[0] for m in codes], name=name)
                     for name, row in rows.iterrows()])
    fig.update_layout(polar=dict(radialaxis=dict(range=[0, 10])), colorway=COLORS)
    st.plotly_chart(fig)


def about_page():
    st.header("Tentang sistem")
    st.write("Memilih lantai berarti menimbang harga, kondisi ruangan, dan perawatan sekaligus. "
             "Proyek ini adalah sistem pendukung keputusan untuk membantu pertimbangan itu.")
    st.subheader("Cara rekomendasi dihitung")
    st.markdown(f"""1. Material disaring menurut aturan ruangan, durabilitas minimum, dan budget ditambah toleransi.
2. Total biaya per m² dan skor perawatan (M) distandardisasi dengan StandardScaler pada {len(df)} material.
3. K-Nearest Neighbors (jarak Euclidean, berbobot) mengurutkan kandidat terdekat ke target harga dan M = 10.

KNN di sini mencari kemiripan, bukan klasifikasi, sehingga tidak ada angka akurasi atau tingkat keyakinan.""")
    show_guide()


st.markdown("<div class='brand'>Lantai per meter</div>", unsafe_allow_html=True)
PAGES = {"Beranda": home_page, "Jelajahi": catalog_page, "Rekomendasi": picker_page,
         "Bandingkan": compare_page, "Rencana": plan_page, "Tentang": about_page}
st.radio("Menu", list(PAGES), key="page", horizontal=True, label_visibility="collapsed")
PAGES[state.page]()
st.caption("Harga memakai nilai tengah rentang referensi. Skor 1–10 adalah kurasi internal tim.")
