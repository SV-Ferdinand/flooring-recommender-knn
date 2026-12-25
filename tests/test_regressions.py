import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from src.formatting import rupiah

APP = str(Path(__file__).resolve().parent.parent / "app.py")
GRANITE = {"name": "Granite", "price": 575000.0}


def app(page, pick=None, area=16.0):
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["page"] = page
    at.session_state["rooms"] = [{"id": 1, "func": "Dapur", "area": area, "pick": pick}]
    return at.run()


def keys(at):
    return [b.key for b in at.button]


class ReplacementDialogTest(unittest.TestCase):
    """B1: reopening the dialog must not keep the earlier room or confirmation."""

    def test_reopened_dialog_is_fresh(self):
        at = app("Jelajahi", pick=GRANITE)
        opener = next(b.key for b in at.button if b.key.startswith("plan_"))
        at.button(key=opener).click().run()
        at.selectbox[-1].set_value(1)
        at.button(key=opener).click().run()
        self.assertIsNone(at.selectbox[-1].value)
        self.assertEqual(len(at.checkbox), 0)


class RoundingTest(unittest.TestCase):
    """C1: float error must not drop one rupiah."""

    def test_formatter_rounds(self):
        self.assertEqual(rupiah(310000 * 1.13), "Rp350.300")

    def test_plan_page_total_and_parts(self):
        at = app("Rencana", pick={"name": "LVT", "price": 310000.0}, area=1.13)
        texts = [m.value for m in at.markdown]
        self.assertEqual(at.metric[0].value, "Rp350.300")
        self.assertIn("Total estimasi **Rp350.300**", texts)
        parts = next(t for t in texts if t.startswith("- Material"))
        amounts = [int(line.split("Rp")[1].replace(".", "")) for line in parts.splitlines()]
        self.assertEqual(sum(amounts), 350300)


class RoomDeletionTest(unittest.TestCase):
    """B2: a room holding a material needs confirmation before it is removed."""

    def test_cancel_keeps_room(self):
        at = app("Rencana", pick=GRANITE)
        at.button(key="del1").click().run()
        self.assertEqual(len(at.session_state["rooms"]), 1)
        at.button(key="keep1").click().run()
        self.assertEqual(at.session_state["rooms"][0]["pick"], GRANITE)
        self.assertNotIn("yes1", keys(at))

    def test_confirm_removes_room(self):
        at = app("Rencana", pick=GRANITE)
        at.button(key="del1").click().run()
        at.button(key="yes1").click().run()
        self.assertEqual(at.session_state["rooms"], [])

    def test_leaving_page_cancels(self):
        at = app("Rencana", pick=GRANITE)
        at.button(key="del1").click().run()
        at.radio(key="page").set_value("Beranda").run()
        at.radio(key="page").set_value("Rencana").run()
        self.assertNotIn("yes1", keys(at))

    def test_empty_room_is_removed_directly(self):
        at = app("Rencana")
        at.button(key="del1").click().run()
        self.assertEqual(at.session_state["rooms"], [])


if __name__ == "__main__":
    unittest.main()
