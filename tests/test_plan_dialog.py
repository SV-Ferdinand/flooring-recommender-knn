"""The add-to-plan dialog, the only guard for room rules and replacement."""
import unittest

from src.recommender import load_catalog
from tests.helpers import button, room, start

SAVE = "Simpan ke rencana"
DF = load_catalog().set_index("Nama_Material")


class Dialog:
    """AppTest only redraws a dialog when its opener is clicked in the same run.

    Each real opening gets fresh widget keys, so winding `opening` back by one
    keeps the same dialog "open" across an interaction.
    """

    def __init__(self, at, opener):
        self.at, self.opener = at, opener
        at.button(key=opener).click().run()

    def act(self, widget_action):
        widget_action()
        self.at.session_state["opening"] = self.at.session_state["opening"] - 1
        self.at.button(key=self.opener).click().run()
        assert not self.at.exception, self.at.exception[0].value

    def choose_room(self, room_id):
        self.act(lambda: self.at.selectbox[-1].set_value(room_id))


def catalog_opener(at, material):
    return f"plan_cat_{list(DF.index).index(material)}"


def open_from_catalog(rooms, material, **state):
    at = start("Jelajahi", rooms=rooms, **state)
    return at, Dialog(at, catalog_opener(at, material))


class PlanDialogTest(unittest.TestCase):
    def test_no_room_is_preselected_from_catalog(self):
        at, _ = open_from_catalog([room(1)], "Granite")
        self.assertIsNone(at.selectbox[-1].value)
        self.assertNotIn(SAVE, [b.label for b in at.button])

    def test_unsuitable_room_is_blocked_with_reason(self):
        at, dialog = open_from_catalog([room(1, "Kamar Mandi")], "Marble")
        dialog.choose_room(1)
        self.assertTrue(button(at, SAVE).disabled)
        self.assertIn("tidak bisa dipasang di Kamar Mandi", at.error[0].value)

    def test_save_fills_only_the_chosen_room(self):
        at, dialog = open_from_catalog([room(1), room(2, "Ruang Tamu")], "Granite")
        dialog.choose_room(2)
        dialog.act(lambda: button(at, SAVE).click())
        first, second = at.session_state["rooms"]
        self.assertIsNone(first["pick"])
        self.assertEqual(second["pick"], {"name": "Granite", "price": float(DF.Total_Biaya_m2["Granite"])})

    def test_replacement_needs_confirmation(self):
        old = room(1, material="Granite", price=575_000)
        at, dialog = open_from_catalog([old], "Porcelain Tile")
        dialog.choose_room(1)
        self.assertTrue(button(at, SAVE).disabled)
        self.assertEqual(at.session_state["rooms"][0]["pick"]["name"], "Granite")
        dialog.act(lambda: at.checkbox[0].check())
        self.assertFalse(button(at, SAVE).disabled)
        dialog.act(lambda: button(at, SAVE).click())
        self.assertEqual(at.session_state["rooms"][0]["pick"]["name"], "Porcelain Tile")

    def test_same_material_cannot_be_saved_again(self):
        at, dialog = open_from_catalog([room(1, material="Granite", price=575_000)], "Granite")
        dialog.choose_room(1)
        self.assertTrue(button(at, SAVE).disabled)

    def test_budget_and_durability_warn_but_do_not_block(self):
        at, dialog = open_from_catalog([room(1, "Ruang Tamu")], "Marble", budget=100_000, min_d=10)
        dialog.choose_room(1)
        self.assertEqual(len(at.warning), 2)
        self.assertFalse(button(at, SAVE).disabled)

    def test_empty_room_list_points_to_plan_and_creates_nothing(self):
        at, _ = open_from_catalog([], "Granite")
        self.assertIn("Belum ada ruangan", at.info[0].value)
        self.assertIn("Buka Rencana", [b.label for b in at.button])
        self.assertEqual(at.session_state["rooms"], [])

    def test_compare_page_uses_the_same_guard(self):
        at = start("Bandingkan", rooms=[room(1, "Kamar Mandi")], compare=["Marble", "Granite"])
        dialog = Dialog(at, "cmpplan_0")
        dialog.choose_room(1)
        self.assertTrue(button(at, SAVE).disabled)

    def test_recommendation_does_not_overwrite_silently(self):
        old = room(1, material="Granite", price=575_000)
        at = start("Rekomendasi", rooms=[old])
        at.button(key="add_Porcelain Tile").click().run()
        self.assertEqual(at.session_state["rooms"][0]["pick"]["name"], "Granite")
        self.assertEqual(at.selectbox[-1].value, 1)
        self.assertTrue(button(at, SAVE).disabled)


if __name__ == "__main__":
    unittest.main()
