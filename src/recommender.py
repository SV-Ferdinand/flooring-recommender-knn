from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "materials.csv"
KNN_FEATURES = ["Total_Biaya_m2", "M"]

ROOM_RULES = {
    "Kamar Mandi": "WR >= 8 and SR >= 8",
    "Dapur": "WR >= 7",
    "Garasi": "TR >= 8 and D >= 8",
    "Teras": "WR >= 7 and SR >= 7 and Outdoor_OK == 1",
    "Kamar Utama": "Hanya syarat durabilitas minimum",
    "Ruang Tamu": "Hanya syarat durabilitas minimum",
}


def load_catalog(path: Path = DATA_PATH) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["Total_Biaya_m2"] = (
        df["Harga_Material"] + df["Biaya_Jasa"] + df["Biaya_Perekat"]
    )
    return df


def fit_scaler(df: pd.DataFrame) -> StandardScaler:
    scaler = StandardScaler()
    scaler.fit(df[KNN_FEATURES])
    return scaler


def apply_hard_filter(
    df: pd.DataFrame,
    ruangan: str,
    min_durabilitas: int,
    budget_m2: int,
    toleransi_persen: float = 0.10,
) -> pd.DataFrame:
    filtered = df.copy()

    if ruangan == "Kamar Mandi":
        filtered = filtered[(filtered["WR"] >= 8) & (filtered["SR"] >= 8)]
    elif ruangan == "Dapur":
        filtered = filtered[filtered["WR"] >= 7]
    elif ruangan == "Garasi":
        filtered = filtered[(filtered["TR"] >= 8) & (filtered["D"] >= 8)]
    elif ruangan == "Teras":
        filtered = filtered[
            (filtered["WR"] >= 7)
            & (filtered["SR"] >= 7)
            & (filtered["Outdoor_OK"] == 1)
        ]

    filtered = filtered[filtered["D"] >= min_durabilitas]
    batas_atas = budget_m2 * (1 + toleransi_persen)
    filtered = filtered[filtered["Total_Biaya_m2"] <= batas_atas]
    return filtered.reset_index(drop=True)


def build_pros_cons(
    row: pd.Series, budget_m2: int, ruangan: str, min_durabilitas: int
) -> tuple[list[str], list[str]]:
    pros, cons = [], []

    selisih = budget_m2 - row["Total_Biaya_m2"]
    if selisih > 0:
        pros.append(f"Lebih hemat Rp{int(selisih):,}/m² dari budget.")
    elif selisih == 0:
        pros.append("Harga tepat sesuai budget.")
    else:
        cons.append(f"Melebihi budget Rp{int(abs(selisih)):,}/m² (masih dalam toleransi).")

    awet = int(row["D"])
    kata_awet = "Sangat awet" if awet >= 9 else "Awet"
    if awet > min_durabilitas:
        pros.append(f"{kata_awet} (D={awet}), melebihi minimum ({min_durabilitas}).")
    else:
        pros.append(f"{kata_awet} (D={awet}), memenuhi minimum ({min_durabilitas}).")

    rawat = int(row["M"])
    if rawat >= 8:
        pros.append(f"Perawatan harian mudah (M={rawat}).")
    elif rawat <= 5:
        cons.append(f"Perawatan ekstra/berkala (M={rawat}, mis. sealing/coating).")

    kategori = row["Kategori"]
    if kategori in ["Synthetic", "Resin", "Resilient"]:
        cons.append("Material sintetis/resin rawan pudar bila terkena UV langsung.")
        if row["Nama_Material"] == "Epoxy Flooring" and ruangan == "Teras":
            cons.append("Untuk outdoor wajib pakai sistem epoxy tahan UV.")
    elif kategori == "Ceramic & Tile":
        cons.append("Sambungan nat perlu dibersihkan rutin agar tidak menghitam.")
        if ruangan in ["Kamar Utama", "Ruang Tamu"]:
            cons.append("Permukaan cenderung terasa dingin di telapak kaki.")
    elif kategori == "Natural Stone":
        cons.append("Batu alam berpori/berat: perhatikan sealer dan kesiapan tukang.")
    elif kategori in ["Wood", "Bio-based"]:
        cons.append("Sensitif terhadap kelembapan, genangan air, dan rayap.")
    elif kategori in ["Cement", "Composite"]:
        cons.append("Rawan retak rambut/debu bila substrat atau coating kurang optimal.")

    return pros, cons


def recommend(
    df: pd.DataFrame,
    scaler: StandardScaler,
    budget_m2: int,
    ruangan: str,
    min_durabilitas: int,
    luas_m2: float = 1.0,
    toleransi_persen: float = 0.10,
    weight_harga: float = 3.0,
    mode: str = "budget_match",
    top_k: int = 3,
) -> tuple[pd.DataFrame, dict]:
    filtered = apply_hard_filter(
        df, ruangan, min_durabilitas, budget_m2, toleransi_persen
    )
    if filtered.empty:
        return pd.DataFrame(), {"target_harga": None, "kandidat_count": 0}

    data_scaled = scaler.transform(filtered[KNN_FEATURES])
    target_harga = (
        int(filtered["Total_Biaya_m2"].min())
        if mode == "best_value"
        else int(budget_m2)
    )
    query_df = pd.DataFrame([[target_harga, 10]], columns=KNN_FEATURES)
    query_scaled = scaler.transform(query_df)

    # Bobot efektif w pada rumus Euclidean = sqrt(w) pada tiap fitur
    bobot = np.sqrt(np.array([weight_harga, 1.0]))
    data_w = data_scaled * bobot
    query_w = query_scaled * bobot

    k = min(top_k, len(filtered))
    knn = NearestNeighbors(n_neighbors=k, metric="euclidean")
    knn.fit(data_w)
    distances, indices = knn.kneighbors(query_w)

    results = filtered.iloc[indices[0]].copy().reset_index(drop=True)
    results["Jarak_Euclidean"] = np.round(distances[0], 3)
    results["Total_Ruangan"] = results["Total_Biaya_m2"] * luas_m2

    pros_list, cons_list = [], []
    for _, row in results.iterrows():
        p, c = build_pros_cons(row, budget_m2, ruangan, min_durabilitas)
        pros_list.append(p)
        cons_list.append(c)

    results["Pros"] = pros_list
    results["Cons"] = cons_list

    meta = {
        "target_harga": target_harga,
        "kandidat_count": len(filtered),
        "query_vector": [target_harga, 10],
        "batas_atas": budget_m2 * (1 + toleransi_persen),
    }
    return results, meta