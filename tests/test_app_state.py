"""State across pages, empty states and list controls."""
import unittest

from tests.helpers import go, room, start


def result_names(at):
    return [b.key[4:] for b in at.button if b.key.startswith("add_")]


class SessionStateTest(unittest.TestCase):
    def test_settings_survive_page_changes(self):
        at = start("Rekomendasi")
        at.select_slider(key="budget").set_value(1_000_000)
        at.slider(key="min_d").set_value(6)
        at.slider(key="tolerance").set_value(20)
        at.slider(key="weight").set_value(2.0)
        at.radio(key="priority").set_value("Paling hemat")
        at.run()
        go(go(at, "Tentang"), "Rekomendasi")
        state = at.session_state
        self.assertEqual((state["budget"], state["min_d"], state["tolerance"], state["weight"], state["priority"]),
                         (1_000_000, 6, 20, 2.0, "Paling hemat"))

    def test_new_room_never_reuses_a_deleted_id(self):
        at = start("Rencana")
        at.button(key="del1").click().run()
        for _ in range(2):
            next(b for b in at.button if b.label == "+ Tambah").click().run()
        self.assertEqual([r["id"] for r in at.session_state["rooms"]], [2, 3])

    def test_deleting_the_active_room_falls_back(self):
        at = start("Rencana", rooms=[room(1), room(2, "Ruang Tamu")], active=1, next_id=3)
        at.button(key="del1").click().run()
        go(at, "Rekomendasi")
        self.assertEqual(at.session_state["active"], 2)

    def test_change_material_targets_that_room(self):
        at = start("Rencana", rooms=[room(1), room(2, "Ruang Tamu")], next_id=3)
        at.button(key="pick2").click().run()
        self.assertEqual((at.session_state["page"], at.session_state["active"]), ("Rekomendasi", 2))


class CompareTest(unittest.TestCase):
    def test_toggle_limit_and_persistence(self):
        at = start("Jelajahi")
        keys = [b.key for b in at.button if b.key.startswith("cmp_")][:4]
        for key in keys:
            at.button(key=key).click().run()
        picked = list(at.session_state["compare"])
        self.assertEqual(len(picked), 3)
        go(at, "Bandingkan")
        self.assertEqual(at.multiselect(key="compare").value, picked)
        go(at, "Jelajahi")
        at.button(key=keys[0]).click().run()
        self.assertEqual(list(at.session_state["compare"]), picked[1:])


class EmptyAndSearchTest(unittest.TestCase):
    def test_no_rooms_on_recommendation_page(self):
        at = start("Rekomendasi", rooms=[])
        self.assertIn("Tambahkan ruangan", at.info[0].value)

    def test_no_results_shows_warning(self):
        at = start("Rekomendasi", budget=100_000)
        self.assertIn("Belum ada yang cocok", at.warning[0].value)
        self.assertEqual(result_names(at), [])

    def test_search_hidden_for_short_lists_does_not_filter(self):
        at = start("Rekomendasi", search="zzz")
        self.assertEqual(len(at.text_input), 0)
        self.assertGreater(len(result_names(at)), 0)

    def test_search_without_match_explains_and_resets_on_room_change(self):
        at = start("Rekomendasi", budget=2_000_000, rooms=[room(1), room(2, "Ruang Tamu")])
        at.text_input(key="search").set_value("zzz").run()
        self.assertIn("Tidak ada nama yang cocok", at.info[0].value)
        at.selectbox(key="active").set_value(2).run()
        self.assertEqual(at.session_state["search"], "")

    def test_catalog_empty_search(self):
        at = start("Jelajahi", catalog_query="zzz")
        self.assertIn("Tidak ada yang cocok", at.info[0].value)

    def test_catalog_category_and_price_sort(self):
        at = start("Jelajahi", cat="Wood", sort="Harga terendah")
        cards = [m.value for m in at.markdown if "estimasi terpasang" in m.value]
        self.assertEqual(len(cards), 3)
        self.assertTrue(all("  \nWood  \n" in c for c in cards))
        prices = [int(c.split("Rp")[1].split(" ")[0].replace(".", "")) for c in cards]
        self.assertEqual(prices, sorted(prices))


if __name__ == "__main__":
    unittest.main()
