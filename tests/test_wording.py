import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from src.recommender import fit_scaler, load_catalog, recommend

ROOT = Path(__file__).resolve().parent.parent
APP = str(ROOT / "app.py")
UNVERIFIED = "Catatan umum kategori (belum terverifikasi): "


def all_results():
    df = load_catalog()
    scaler = fit_scaler(df)
    for room in ("Teras", "Ruang Tamu", "Dapur"):
        results, _ = recommend(df=df, scaler=scaler, budget_m2=2_000_000, ruangan=room,
                               min_durabilitas=1, top_k=len(df))
        yield from (row for _, row in results.iterrows())


class ProsConsWordingTest(unittest.TestCase):
    rows = list(all_results())

    def test_no_termite_or_uv_claims_by_category(self):
        for row in self.rows:
            text = " ".join(row["Pros"] + row["Cons"])
            self.assertNotIn("rayap", text)
            self.assertNotIn("pudar", text)

    def test_durability_is_a_score_not_praise(self):
        cork = next(r for r in self.rows if r["Nama_Material"] == "Cork")
        self.assertIn("Skor durabilitas D=6, melebihi minimum (1).", cork["Pros"])
        for row in self.rows:
            self.assertNotIn("awet", " ".join(row["Pros"]).lower())

    def test_maintenance_score_means_ease(self):
        for row in self.rows:
            m = int(row["M"])
            if m >= 8:
                self.assertIn(f"Skor kemudahan perawatan (M={m}).", row["Pros"])
            elif m <= 5:
                self.assertIn(f"Skor kemudahan perawatan relatif rendah (M={m}).", row["Cons"])

    def test_epoxy_outdoor_note_follows_dataset_and_is_unverified(self):
        epoxy = next(r for r in self.rows if r["Nama_Material"] == "Epoxy Flooring")  # Teras comes first
        self.assertIn("outdoor hanya sistem tahan cuaca/UV", epoxy["Indoor_Outdoor"])
        self.assertIn("Menurut dataset (belum diverifikasi): outdoor hanya untuk sistem tahan cuaca/UV.", epoxy["Cons"])

    def test_category_notes_are_marked_unverified(self):
        for row in self.rows:
            for text in row["Cons"]:
                if not text.startswith(("Melebihi budget", "Skor kemudahan perawatan", "Menurut dataset (belum diverifikasi)")):
                    self.assertTrue(text.startswith(UNVERIFIED), text)


class RankingExplanationTest(unittest.TestCase):
    def page(self, name):
        at = AppTest.from_file(APP, default_timeout=60)
        at.session_state["page"] = name
        at.run()
        self.assertFalse(at.exception)
        return " ".join(m.value for m in [*at.markdown, *at.caption])

    def test_distance_is_explained(self):
        for page in ("Rekomendasi", "Tentang"):
            text = self.page(page)
            self.assertIn("bukan skor kualitas, persentase kecocokan, atau tingkat keyakinan", text)
            self.assertIn("tidak punya aturan pemecah seri", text)

    def test_home_does_not_say_ranking_is_by_budget_only(self):
        text = self.page("Beranda")
        self.assertNotIn("diurutkan dari budget", text)
        self.assertIn("budget atau kandidat termurah", text)


if __name__ == "__main__":
    unittest.main()
