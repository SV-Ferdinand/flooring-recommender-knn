"""Input matrix and snapshot function for the recommender baseline.

Regenerate only for an intentional behaviour change:
    python -m tests.baseline_cases --force
"""
import gzip
import itertools
import json
import sys
from pathlib import Path

from src.recommender import fit_scaler, load_catalog, recommend

BASELINE = Path(__file__).with_name("baseline.json.gz")

GRID = {
    "ruangan": ["Kamar Mandi", "Dapur", "Garasi", "Teras", "Kamar Utama", "Ruang Tamu"],
    # includes an empty-result budget and an exact catalogue price (397.500)
    "budget_m2": [300_000, 397_500, 450_000, 600_000, 1_000_000, 2_000_000],
    "min_durabilitas": [1, 8, 9, 10],
    "toleransi_persen": [0.0, 0.10, 0.20],
    "weight_harga": [1.0, 3.0, 5.0],
    "mode": ["budget_match", "best_value"],
}


def cases():
    for values in itertools.product(*GRID.values()):
        yield {**dict(zip(GRID, values)), "luas_m2": 16.0, "top_k": 26}
    # the function's default top_k, and a fractional area
    for room in GRID["ruangan"]:
        yield {"ruangan": room, "budget_m2": 600_000, "min_durabilitas": 8,
               "luas_m2": 7.5, "top_k": 3}


def snapshot(df, scaler, params):
    results, meta = recommend(df=df, scaler=scaler, **params)
    # The dataset has no ID column, so a material's ID is its CSV row number.
    row_of = {name: i for i, name in enumerate(df["Nama_Material"])}
    rows = [] if results.empty else [
        {
            "id": row_of[r["Nama_Material"]],
            "name": r["Nama_Material"],
            "distance": float(r["Jarak_Euclidean"]),
            "total_m2": int(r["Total_Biaya_m2"]),
            "total_room": float(r["Total_Ruangan"]),
            "pros": list(r["Pros"]),
            "cons": list(r["Cons"]),
        }
        for _, r in results.iterrows()
    ]
    return json.loads(json.dumps({"params": params, "meta": meta, "results": rows}, default=int))


def build():
    df = load_catalog()
    scaler = fit_scaler(df)
    return [snapshot(df, scaler, params) for params in cases()]


def serialise(data) -> bytes:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


if __name__ == "__main__":
    if BASELINE.exists() and "--force" not in sys.argv:
        sys.exit("Baseline already exists. Use --force to replace it.")
    BASELINE.write_bytes(gzip.compress(serialise(build()), mtime=0))
    print("wrote", BASELINE)
