import re
import unittest

from src.recommender import KNN_FEATURES, fit_scaler, load_catalog, recommend
from tests.helpers import start

DF = load_catalog()


def rupiah_value(text, default_unit):
    number, unit = re.fullmatch(r"(?:Rp)?([\d.]+)(k|jt)?\+?", text).groups()
    return float(number) * {"k": 1_000, "jt": 1_000_000}[unit or default_unit]


class DatasetTest(unittest.TestCase):
    def test_names_are_unique_and_nothing_is_missing(self):
        self.assertTrue(DF["Nama_Material"].is_unique)
        self.assertEqual(int(DF.isna().sum().sum()), 0)

    def test_scores_and_costs_are_in_range(self):
        for column in ("WR", "M", "D", "SR", "TR"):
            self.assertTrue(DF[column].between(1, 10).all(), column)
        self.assertTrue(DF["Outdoor_OK"].isin([0, 1]).all())
        for column in ("Harga_Material", "Biaya_Jasa", "Biaya_Perekat"):
            self.assertTrue((DF[column] > 0).all(), column)

    def test_total_is_the_sum_of_its_parts(self):
        parts = DF["Harga_Material"] + DF["Biaya_Jasa"] + DF["Biaya_Perekat"]
        self.assertTrue((DF["Total_Biaya_m2"] == parts).all())

    def test_material_price_matches_its_reference_range(self):
        for row in DF.itertuples():
            ends = row.Range_Harga_Ref.split("-")
            high = rupiah_value(ends[-1], "k")
            low = rupiah_value(ends[0], "k")
            self.assertEqual(row.Harga_Material, (low + high) / 2, row.Nama_Material)

    def test_every_material_shows_an_image_in_the_catalog(self):
        at = start("Jelajahi")
        self.assertEqual(len(at.get("image")), len(DF))


class FilterVersusRankingTest(unittest.TestCase):
    ARGS = dict(budget_m2=2_000_000, ruangan="Kamar Mandi", min_durabilitas=1, top_k=26)

    def ranked(self, df):
        results, _ = recommend(df=df, scaler=fit_scaler(df), **self.ARGS)
        return list(zip(results["Nama_Material"], results["Jarak_Euclidean"]))

    def test_only_price_and_maintenance_are_ranking_features(self):
        self.assertEqual(KNN_FEATURES, ["Total_Biaya_m2", "M"])

    def test_changing_filter_scores_of_passing_rows_keeps_the_ranking(self):
        base = self.ranked(DF)
        changed = DF.copy()
        changed.loc[changed["Nama_Material"].isin([n for n, _ in base]), ["D", "WR", "SR", "TR"]] = 10
        self.assertEqual(self.ranked(changed), base)

    def test_changing_maintenance_does_change_the_distances(self):
        """Control for the test above: a ranking feature must have an effect."""
        base = self.ranked(DF)
        changed = DF.copy()
        changed.loc[changed["Nama_Material"] == base[0][0], "M"] = 1
        self.assertNotEqual(dict(self.ranked(changed))[base[0][0]], base[0][1])

    def test_distances_never_decrease_down_the_list(self):
        distances = [d for _, d in self.ranked(DF)]
        self.assertEqual(distances, sorted(distances))


if __name__ == "__main__":
    unittest.main()
