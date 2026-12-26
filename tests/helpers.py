from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def room(i, func="Dapur", material=None, price=0.0, area=16.0):
    pick = {"name": material, "price": float(price)} if material else None
    return {"id": i, "func": func, "area": area, "pick": pick}


def start(page, **state):
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["page"] = page
    for key, value in state.items():
        at.session_state[key] = value
    at.run()
    assert not at.exception, at.exception[0].value
    return at


def go(at, page):
    at.radio(key="page").set_value(page).run()
    assert not at.exception, at.exception[0].value
    return at


def button(at, label):
    return next(b for b in at.button if b.label == label)
