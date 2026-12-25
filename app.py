from pathlib import Path

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.formatting import rupiah
from src.recommender import ROOM_RULES, check_room, fit_scaler, load_catalog, recommend

ASSETS_DIR = Path(__file__).resolve().parent / "assets" / "images"
COLORS = ["#2F4B3C", "#A4553A", "#4F6D8C"]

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


def find_local_image(name: str) -> Path | None:
    slug = name.lower().replace("(", "").replace(")", "").replace("/", "_").replace(" ", "_")
    for ext in [".jpg", ".jpeg", ".png", ".webp"]:
        path = ASSETS_DIR / f"{slug}{ext}"
        if path.exists():
            return path
    return None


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
    st.session_state.pop("confirm_delete", None)


def ask_remove(room):
    if room["pick"]:
        st.session_state.confirm_delete = room["id"]
    else:
        remove_room(room["id"])


def choose(room, item):
    room["pick"] = item
    state.flash = f"{item['name']} ditambahkan ke {room['func']}"


@st.dialog("Tambah ke Rencana")
def plan_dialog(name, room_id, opening):
    row = df.set_index("Nama_Material").loc[name]
    st.markdown(f"**{name}** · {rupiah(row['Total_Biaya_m2'])} /m²")
    if not state.rooms:
        st.info("Belum ada ruangan. Tambahkan dulu di halaman Rencana.")
        if st.button("Buka Rencana"):
            state.next_page = "Rencana"
            st.rerun()
        return
    rooms = {r["id"]: r for r in state.rooms}
    labels = {r["id"]: f"{n}. {r['func']} ({r['area']:g} m²) · {r['pick']['name'] if r['pick'] else 'kosong'}"
              for n, r in enumerate(state.rooms, 1)}
    ids = list(rooms)
    rid = st.selectbox("Ruangan tujuan", ids, index=ids.index(room_id) if room_id in ids else None,
                       format_func=labels.get, placeholder="Pilih ruangan", key=f"dest_{opening}")
    if rid is None:
        return
    room = rooms[rid]
    reasons = check_room(row, room["func"])
    old = room["pick"]["name"] if room["pick"] else None
    confirmed = True
    if reasons:
        st.error(f"{name} tidak bisa dipasang di {room['func']}: {'; '.join(reasons)}.")
    elif old == name:
        st.info("Material ini sudah dipakai di ruangan tersebut.")
    else:
        if row["D"] < state.min_d:
            st.warning(f"Catatan: D {row['D']:g} di bawah durabilitas minimal pilihanmu ({state.min_d}).")
        if row["Total_Biaya_m2"] > state.budget:
            st.warning(f"Catatan: {rupiah(row['Total_Biaya_m2'] - state.budget)} /m² di atas budget.")
        if old:
            confirmed = st.checkbox(f"Ya, ganti {old} dengan {name}", key=f"ok_{opening}_{rid}")
    if st.button("Simpan ke rencana", type="primary", disabled=bool(reasons) or old == name or not confirmed):
        choose(room, {"name": name, "price": float(row["Total_Biaya_m2"])})
        st.rerun()


def open_plan_dialog(name, room_id=None):
    state.opening = state.get("opening", 0) + 1
    plan_dialog(name, room_id, state.opening)


def go_to_next(page):
    state.next_page = page
    st.rerun()


def compare_button(slot, name, key):
    on = name in state.compare
    slot.button("✓ Dibandingkan" if on else "Bandingkan", key=key, on_click=toggle_compare, args=(name,))


def score_line(row):
    return f"WR {row['WR']:g} · D {row['D']:g} · M {row['M']:g}"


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


def cost_breakdown(row, area):
    """Parts of a room total; the last part absorbs rounding so they always add up."""
    total = round(row["Total_Biaya_m2"] * area)
    material = round(row["Harga_Material"] * area)
    service = round(row["Biaya_Jasa"] * area)
    return material, service, total - material - service


def room_card(room):
    pick, rid = room["pick"], room["id"]
    with st.container(border=True, key=f"card_room_{rid}"):
        st.markdown(f"**{room['func']}** · {room['area']:g} m²")
        if pick:
            row = df.set_index("Nama_Material").loc[pick["name"]]
            pic, info = st.columns([1, 3])
            texture(pic, pick["name"])
            info.markdown(f"### {pick['name']}")
            info.markdown(f"Total estimasi **{rupiah(pick['price'] * room['area'])}**")
            material, service, glue = cost_breakdown(row, room["area"])
            info.markdown(f"- Material: {rupiah(material)}\n- Jasa pasang (estimasi): {rupiah(service)}\n"
                          f"- Perekat (estimasi): {rupiah(glue)}")
            over = pick["price"] - state.budget
            note = f" · lebih {rupiah(over)}" if over > 0 else ""
            st.progress(min(pick["price"] / state.budget, 1.0),
                        text=f"{rupiah(pick['price'])} / {rupiah(state.budget)} per m² · "
                             f"{pick['price'] / state.budget:.0%} dari budget{note}")
        else:
            st.caption("Belum ada material")
        if state.get("confirm_delete") == rid:
            st.warning(f"Hapus {room['func']} beserta pilihan {pick['name']}?")
            x, y = st.columns(2)
            x.button("Ya, hapus", key=f"yes{rid}", type="primary", on_click=remove_room, args=(rid,))
            y.button("Batal", key=f"keep{rid}", on_click=state.pop, args=("confirm_delete", None))
            return
        x, y = st.columns(2)
        x.button("Ganti material" if pick else "+ Pilih material", key=f"pick{rid}",
                 type="secondary" if pick else "primary", on_click=go_to, args=("Rekomendasi", rid))
        y.button("Hapus ruangan", key=f"del{rid}", type="tertiary", on_click=ask_remove, args=(room,))


def plan_page():
    total = sum(r["pick"]["price"] * r["area"] for r in state.rooms if r["pick"])
    done = sum(bool(r["pick"]) for r in state.rooms)
    st.header("Rencana proyek")
    left, right = st.columns(2)
    left.metric("Estimasi total proyek", rupiah(total))
    right.metric("Ruangan terisi", f"{done} dari {len(state.rooms)}")
    st.caption(f"Budget acuan {rupiah(state.budget)} per m² berlaku untuk semua ruangan (diatur di Rekomendasi). "
               "Biaya jasa dan perekat adalah estimasi aplikasi; sumbernya tidak terdokumentasi.")
    for room in state.rooms:
        room_card(room)

    st.divider()
    a, b, c = st.columns([2, 1, 1], vertical_alignment="bottom")
    a.selectbox("Tambah ruangan", functions, key="new_func")
    b.number_input("Luas (m²)", 1.0, 500.0, 9.0, 1.0, key="new_area")
    c.button("+ Tambah", on_click=add_room)


def result_card(i, row, room):
    name = row["Nama_Material"]
    with st.container(border=True, key=f"card_rec_{i}"):
        pic, info = st.columns([2, 3], vertical_alignment="center")
        texture(pic, name)
        info.markdown(f"### {name}" if i == 0 else f"#### {name}")
        gap = state.budget - row["Total_Biaya_m2"]
        fit = f"{rupiah(gap)} di bawah budget" if gap >= 0 else f"{rupiah(-gap)} di atas budget (dalam toleransi)"
        info.markdown(f"Peringkat {i + 1} · **{rupiah(row['Total_Biaya_m2'])}** /m² · {fit}")
        info.markdown(f"Dipakai untuk peringkat: harga, **M {row['M']:g}**  \nInfo saringan: D {row['D']:g}, WR {row['WR']:g}")
        info.caption(f"Estimasi {room['area']:g} m²: {rupiah(row['Total_Ruangan'])}")
        x, y = info.columns(2)
        if x.button("Tambah ke Rencana", key=f"add_{name}", type="primary" if i == 0 else "secondary"):
            if room["pick"] and room["pick"]["name"] != name or check_room(row, room["func"]):
                open_plan_dialog(name, room["id"])
            else:
                choose(room, {"name": name, "price": float(row["Total_Biaya_m2"])})
                go_to_next("Rencana")
        compare_button(y, name, f"c_{name}")
        with st.expander("Rincian"):
            st.write(row["Deskripsi"])
            st.write(cost_line(row))
            st.write(f"Jarak Euclidean: {row['Jarak_Euclidean']:.3f} (makin kecil makin dekat ke target)")
            good, bad = st.columns(2)
            good.markdown("**Kelebihan**\n" + "".join(f"\n- {p}" for p in row["Pros"]))
            bad.markdown("**Kekurangan**\n" + "".join(f"\n- {c}" for c in row["Cons"] or ["Tidak ada catatan."]))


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
        st.selectbox("Untuk ruangan", ids, format_func=lambda k: labels.get(k, str(k)), key="active",
                     on_change=lambda: state.update(search=""))
        room = next(r for r in state.rooms if r["id"] == state.active)
        st.caption(f"Aturan: {ROOM_RULES[room['func']]}")
        st.select_slider("Budget per m²", list(range(100_000, 2_000_001, 25_000)), key="budget", format_func=rupiah)
        st.slider("Durabilitas minimal", 1, 10, key="min_d")
        st.radio("Urutkan", ["Paling pas budget", "Paling hemat"], key="priority")
        with st.expander("Pengaturan lanjutan"):
            st.slider("Toleransi (%)", 0, 20, step=5, key="tolerance")
            st.slider("Bobot harga vs perawatan", 1.0, 5.0, step=0.5, key="weight")
        target = "harga kandidat termurah" if state.priority == "Paling hemat" else "budgetmu"
        st.caption(f"**Menyaring:** aturan ruangan, durabilitas minimal, budget + toleransi {state.tolerance}%.\n\n"
                   f"**Mengurutkan:** kedekatan harga ke {target} dan M ke 10, bobot {state.weight:g} : 1. "
                   "D dan WR tidak menentukan peringkat.")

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
        query = ""
        if len(recs) > 6:
            query = st.text_input("Cari", placeholder="Cari nama material", key="search")
        shown = recs[recs["Nama_Material"].str.contains(query, case=False, regex=False)]
        st.caption(f"{len(shown)} material lolos saringan, diurutkan KNN menurut harga dan perawatan (M).")
        if shown.empty:
            st.info("Tidak ada nama yang cocok. Hapus atau ubah kata pencarian.")
        for i, row in shown.iterrows():
            result_card(i, row, room)

        with st.expander("Cara membaca jarak dan urutan"):
            st.write(DISTANCE_NOTE)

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


DISTANCE_NOTE = (
    "Peringkat mengikuti jarak Euclidean dari yang terkecil. Jarak dihitung dari harga dan M yang sudah "
    "distandardisasi; ini bukan skor kualitas, persentase kecocokan, atau tingkat keyakinan. Nilainya "
    "bergantung pada target harga dan bobot, jadi jangan bandingkan antar pengaturan yang berbeda. "
    "Angka tampil dibulatkan 3 desimal. Jika dua jarak benar-benar sama, aplikasi tidak punya aturan "
    "pemecah seri: urutannya mengikuti hasil scikit-learn dan tidak berarti yang satu lebih baik."
)


def cost_line(row):
    return (f"Material {rupiah(row['Harga_Material'])} + jasa {rupiah(row['Biaya_Jasa'])} (estimasi) "
            f"+ perekat {rupiah(row['Biaya_Perekat'])} (estimasi) per m²")


def toggle_compare(name):
    picked = state.compare
    if name in picked:
        state.compare = [n for n in picked if n != name]
        st.toast(f"{name} dikeluarkan dari perbandingan")
    elif len(picked) >= 3:
        st.toast("Maksimal 3 material. Hapus satu di halaman Bandingkan.")
    else:
        state.compare = picked + [name]
        st.toast(f"{name} siap dibandingkan ({len(state.compare)}/3)")


def grid(data, key, cols=3):
    for start in range(0, len(data), cols):
        for col, (i, row) in zip(st.columns(cols, gap="medium"), data.iloc[start:start + cols].iterrows()):
            material_card(col, row, f"{key}_{i}")


def material_card(slot, row, key):
    name = row["Nama_Material"]
    with slot.container(border=True, key=f"card_{key}"):
        texture(st, name)
        st.markdown(f"**{name}**  \n{row['Kategori']}  \n{rupiah(row['Total_Biaya_m2'])} /m² estimasi terpasang")
        st.caption(score_line(row))
        with st.expander("Lihat detail"):
            st.write(row["Deskripsi"])
            st.write(cost_line(row))
            st.write(f"Rentang referensi material: {row['Range_Harga_Ref']}")
            st.write(" · ".join(f"{c} {row[c]:g}" for c in SCORES))
            st.write(row["Indoor_Outdoor"])
        if st.button("Tambah ke Rencana", key=f"plan_{key}", type="primary"):
            open_plan_dialog(name)
        compare_button(st, name, f"cmp_{key}")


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
             ("2. Dapatkan rekomendasi", "Isi ruangan, budget, dan durabilitas untuk menyaring. KNN mengurutkan menurut harga dan perawatan."),
             ("3. Bandingkan", "Sandingkan hingga tiga material.")]
    for col, (title, body) in zip(st.columns(3), steps):
        col.subheader(title)
        col.write(body)
    st.header("Pilihan dari katalog")
    grid(df[df["Nama_Material"].isin(["Porcelain Tile", "SPC Flooring", "Granite"])], "home")
    st.header("Mulai dari budgetmu")
    st.write("Rekomendasi disaring menurut ruangan, durabilitas, dan budget, lalu diurutkan menurut kedekatan harga "
             "ke target (budget atau kandidat termurah) dan skor perawatan.")
    st.button("Mulai rekomendasi", type="primary", on_click=go_to, args=("Rekomendasi",))


def catalog_page():
    st.header("Jelajahi material")
    a, b = st.columns([2, 1])
    query = a.text_input("Cari material", key="catalog_query")
    order = b.selectbox("Urutkan", ["Nama", "Harga terendah", "Harga tertinggi", "Paling awet"], key="sort")
    cat = st.pills("Kategori", ["Semua"] + sorted(df["Kategori"].unique()), key="cat") or "Semua"
    data = df[df["Nama_Material"].str.contains(query, case=False, regex=False)]
    if cat != "Semua":
        data = data[data["Kategori"] == cat]
    col, asc = {"Nama": ("Nama_Material", True), "Harga terendah": ("Total_Biaya_m2", True),
                "Harga tertinggi": ("Total_Biaya_m2", False), "Paling awet": ("D", False)}[order]
    st.caption(f"{len(data)} material. Gambar adalah tekstur representatif, bukan foto produk.")
    if data.empty:
        st.info("Tidak ada yang cocok. Ubah kata kunci atau kategori.")
    grid(data.sort_values(col, ascending=asc), "cat")


def compare_table(rows):
    def line(label, values, best):
        cells = "".join(f"<td class='best'>{t} ✓</td>" if b else f"<td>{t}</td>" for t, b in zip(values, best))
        return f"<tr><th scope='row'>{label}</th>{cells}</tr>"

    price = rows["Total_Biaya_m2"]
    body = line("Estimasi /m²", [rupiah(v) for v in price], (price == price.min()) & (price.nunique() > 1))
    for code, (label, _) in SCORES.items():
        body += line(label.split(" (")[0], [f"{v:g}" for v in rows[code]],
                     (rows[code] == rows[code].max()) & (rows[code].nunique() > 1))
    body += line("Area", list(rows["Indoor_Outdoor"]), [False] * len(rows))
    head = "".join(f"<th scope='col'>{n}</th>" for n in rows.index)
    st.markdown(f"<div class='cmp'><table><tr><th></th>{head}</tr>{body}</table></div>", unsafe_allow_html=True)


def compare_page():
    st.header("Bandingkan material")
    names = st.multiselect("Pilih 2–3 material", sorted(df["Nama_Material"]), key="compare", max_selections=3)
    if len(names) < 2:
        st.info("Pilih minimal dua material untuk melihat perbedaannya.")
        return
    rows = df.set_index("Nama_Material").loc[names]
    for n, (col, (name, row)) in enumerate(zip(st.columns(len(names)), rows.iterrows())):
        texture(col, name)
        col.subheader(name)
        col.caption(cost_line(row))
        col.caption(row["Deskripsi"])
        if col.button("Tambah ke Rencana", key=f"cmpplan_{n}"):
            open_plan_dialog(name)
    compare_table(rows)
    st.caption("✓ skor tertinggi atau estimasi harga terendah di antara pilihanmu.")
    codes = list(SCORES) + list(SCORES)[:1]
    axes = [SCORES[c][0].split(" (")[0].replace(" ", "<br>") for c in codes]
    fig = go.Figure([go.Scatterpolar(r=[row[c] for c in codes], theta=axes, name=name, fill="toself",
                                     fillcolor=f"rgba({int(k[1:3], 16)},{int(k[3:5], 16)},{int(k[5:], 16)},0.12)",
                                     line=dict(color=k))
                     for (name, row), k in zip(rows.iterrows(), COLORS)])
    fig.update_layout(title="Perbandingan skor (0–10)", polar=dict(radialaxis=dict(range=[0, 10])),
                      legend=dict(orientation="h", y=1.18), margin=dict(l=75, r=75, t=110, b=50), height=460)
    st.plotly_chart(fig, config={"displayModeBar": False})


def about_page():
    st.header("Tentang sistem")
    st.write("Memilih lantai berarti menimbang harga, kondisi ruangan, dan perawatan sekaligus. "
             "Proyek ini adalah sistem pendukung keputusan untuk membantu pertimbangan itu.")
    st.subheader("Cara rekomendasi dihitung")
    st.markdown(f"""1. Material disaring menurut aturan ruangan, durabilitas minimum, dan budget ditambah toleransi.
2. Total biaya per m² dan skor perawatan (M) distandardisasi dengan StandardScaler pada {len(df)} material.
3. K-Nearest Neighbors (jarak Euclidean, berbobot) mengurutkan kandidat terdekat ke target harga dan M = 10.

KNN di sini mencari kemiripan, bukan klasifikasi, sehingga tidak ada angka akurasi atau tingkat keyakinan.""")
    st.subheader("Saringan dan peringkat")
    rules = "\n".join(f"| {room} | {rule.replace('>=', '≥').replace('==', '=').replace(' and ', ', ')} |"
                      for room, rule in ROOM_RULES.items())
    st.markdown(f"| Ruangan | Aturan |\n|---|---|\n{rules}")
    st.markdown("""- **Saringan:** aturan ruangan, durabilitas minimal (awal 8), dan budget ditambah toleransi (awal 10%).
- **Peringkat:** hanya total biaya per m² dan M. Bobot awal harga : perawatan adalah 3 : 1. D, WR, SR, dan TR tidak menentukan urutan.""")
    st.subheader("Cara membaca jarak dan urutan")
    st.write(DISTANCE_NOTE)
    st.subheader("Data dan keterbatasan")
    st.markdown("""- Harga material adalah nilai tengah rentang referensi di dataset.
- Biaya jasa dan perekat adalah estimasi aplikasi; sumbernya tidak terdokumentasi.
- Tahun data harga dan wilayah pasar tidak terdokumentasi.
- Skor 1–10 adalah kurasi internal tim, bukan hasil uji laboratorium.
- Deskripsi material dan catatan umum kategori belum diverifikasi dengan referensi.""")
    show_guide()


if "next_page" in state:
    state.page = state.pop("next_page")
if "flash" in state:
    st.toast(state.pop("flash"))
st.markdown("<div class='brand'>Lantai per meter</div>", unsafe_allow_html=True)
PAGES = {"Beranda": home_page, "Jelajahi": catalog_page, "Rekomendasi": picker_page,
         "Bandingkan": compare_page, "Rencana": plan_page, "Tentang": about_page}
counts = {"Bandingkan": len(state.compare), "Rencana": sum(bool(r["pick"]) for r in state.rooms)}
st.radio("Menu", list(PAGES), key="page", format_func=lambda p: f"{p} ({counts[p]})" if counts.get(p) else p, horizontal=True, label_visibility="collapsed")
if state.page != "Rencana":
    state.pop("confirm_delete", None)
PAGES[state.page]()
st.caption("Harga material memakai nilai tengah rentang referensi; jasa dan perekat adalah estimasi aplikasi. "
           "Skor 1–10 adalah kurasi internal tim.")
