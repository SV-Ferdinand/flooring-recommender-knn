from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

from src.formatting import rupiah

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "materials.csv"
KNN_FEATURES = ["Total_Biaya_m2", "M"]

# Physical requirements per room: minimum value for each dataset column.
# User preferences (budget, minimum durability) are not room rules.
ROOM_REQUIREMENTS = {
    "Kamar Mandi": {"WR": 8, "SR": 8},
    "Dapur": {"WR": 7},
    "Garasi": {"TR": 8, "D": 8},
    "Teras": {"WR": 7, "SR": 7, "Outdoor_OK": 1},
    "Kamar Utama": {},
    "Ruang Tamu": {},
}


def _rule_text(requirements: dict[str, int]) -> str:
    if not requirements:
        return "Hanya syarat durabilitas minimum"
    return " and ".join(
        f"{column} == {value}" if column == "Outdoor_OK" else f"{column} >= {value}"
        for column, value in requirements.items()
    )


ROOM_RULES = {room: _rule_text(req) for room, req in ROOM_REQUIREMENTS.items()}


def check_room(material, room: str) -> list[str]:
    """Return why a material breaks a room's rules; an empty list means suitable.

    `material` is a catalogue row (Series or dict). Budget and the user's minimum
    durability are deliberately not checked here. Unknown rooms raise KeyError.
    """
    reasons = []
    for column, minimum in ROOM_REQUIREMENTS[room].items():
        if material[column] >= minimum:
            continue
        if column == "Outdoor_OK":
            reasons.append("Tidak untuk area outdoor")
        else:
            reasons.append(f"{column} {material[column]:g}, perlu ≥ {minimum}")
    return reasons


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

    for column, minimum in ROOM_REQUIREMENTS.get(ruangan, {}).items():
        filtered = filtered[filtered[column] >= minimum]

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
        pros.append(f"Lebih hemat {rupiah(selisih)}/m² dari budget.")
    elif selisih == 0:
        pros.append("Harga tepat sesuai budget.")
    else:
        cons.append(f"Melebihi budget {rupiah(abs(selisih))}/m² (masih dalam toleransi).")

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