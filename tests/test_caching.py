"""Caching must never change or stale what the recommendation page shows."""
import inspect
import json
import unittest
from unittest import mock

import streamlit as st

import src.recommender as engine
from tests.helpers import room, start

DF = engine.load_catalog()
SCALER = engine.fit_scaler(DF)
BASE = dict(budget=2_000_000, priority="Paling pas budget", weight=3.0, tolerance=10, min_d=1)


def direct(func, area, s):
    return engine.recommend(
        df=DF, scaler=SCALER, budget_m2=s["budget"], ruangan=func, min_durabilitas=s["min_d"],
        luas_m2=area, toleransi_persen=s["tolerance"] / 100, weight_harga=s["weight"],
        mode="best_value" if s["priority"] == "Paling hemat" else "budget_match", top_k=len(DF))


def page(func="Ruang Tamu", area=16.0, **changes):
    return start("Rekomendasi", rooms=[room(1, func, area=area)], **{**BASE, **changes})


def shown(at):
    names = [b.key[4:] for b in at.button if b.key.startswith("add_")]
    distances = [m.value.split(": ")[1].split(" ")[0] for m in at.markdown if m.value.startswith("Jarak Euclidean")]
    totals = [c.value for c in at.caption if c.value.startswith("Estimasi ")]
    target = json.loads(at.get("plotly_chart")[0].proto.spec)["layout"]["shapes"][0]["x0"]
    return names, distances, totals, target


class CachingTest(unittest.TestCase):
    def setUp(self):
        st.cache_data.clear()
        st.cache_resource.clear()

    def assert_matches_engine(self, at, func, area, settings):
        results, meta = direct(func, area, settings)
        names, distances, totals, target = shown(at)
        self.assertEqual(names, list(results["Nama_Material"]))
        self.assertEqual(distances, [f"{d:.3f}" for d in results["Jarak_Euclidean"]])
        self.assertEqual(totals, [f"Estimasi {area:g} m²: Rp{round(t):,}".replace(",", ".")
                                  for t in results["Total_Ruangan"]])
        self.assertEqual(target, meta["target_harga"])

    def test_every_parameter_is_part_of_the_key(self):
        """Change one input at a time with a warm cache."""
        self.assert_matches_engine(page(), "Ruang Tamu", 16.0, BASE)
        for change in (dict(budget=450_000), dict(priority="Paling hemat"), dict(weight=1.0),
                       dict(tolerance=0, budget=450_000), dict(min_d=9), dict(func="Dapur"), dict(area=7.33)):
            with self.subTest(**change):
                func, area = change.get("func", "Ruang Tamu"), change.get("area", 16.0)
                settings = {**BASE, **{k: v for k, v in change.items() if k in BASE}}
                self.assert_matches_engine(page(func, area, **settings), func, area, settings)

    def test_unchanged_inputs_do_not_recompute(self):
        with mock.patch.object(engine, "recommend", wraps=engine.recommend) as spy:
            at = page()
            first = shown(at)
            at.run()
            self.assertEqual(spy.call_count, 1)
            self.assertEqual(shown(at), first)
            at.select_slider(key="budget").set_value(450_000).run()
            self.assertEqual(spy.call_count, 2)
            at.select_slider(key="budget").set_value(2_000_000).run()
            self.assertEqual(spy.call_count, 2)
            self.assertEqual(shown(at), first)

    def test_knn_map_is_built_once_per_target(self):
        import plotly.express as px
        with mock.patch.object(px, "scatter", wraps=px.scatter) as spy:
            at = page()
            spec = at.get("plotly_chart")[0].proto.spec
            at.run()
            self.assertEqual(spy.call_count, 1)
            self.assertEqual(at.get("plotly_chart")[0].proto.spec, spec)

    def test_every_recommend_argument_is_passed_by_the_page(self):
        with mock.patch.object(engine, "recommend", wraps=engine.recommend) as spy:
            page()
        self.assertEqual(set(spy.call_args.kwargs), set(inspect.signature(engine.recommend).parameters))


if __name__ == "__main__":
    unittest.main()
