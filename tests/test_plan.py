import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from src.recommender import load_catalog

APP = str(Path(__file__).resolve().parent.parent / "app.py")


class PlanPageTest(unittest.TestCase):
    def test_breakdown_adds_up_to_total(self):
        rows = load_catalog()
        for area in (1.0, 7.33, 16.0, 499.99):
            at = AppTest.from_file(APP, default_timeout=60)
            at.session_state["page"] = "Rencana"
            at.session_state["rooms"] = [
                {"id": i, "func": "Ruang Tamu", "area": area,
                 "pick": {"name": r.Nama_Material, "price": float(r.Total_Biaya_m2)}}
                for i, r in enumerate(rows.itertuples(), 1)
            ]
            at.run()
            self.assertFalse(at.exception)
            texts = [m.value for m in at.markdown]
            totals = [t for t in texts if t.startswith("Total estimasi")]
            parts = [t for t in texts if t.startswith("- Material")]
            self.assertEqual((len(totals), len(parts)), (26, 26))
            amount = lambda text: int(text.replace(".", ""))
            for total, part in zip(totals, parts):
                found = [amount(line.split("Rp")[1]) for line in part.splitlines()]
                self.assertEqual(sum(found), amount(total.split("Rp")[1].strip("* ")))


if __name__ == "__main__":
    unittest.main()
