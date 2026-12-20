"""Headless run of the Streamlit app with the synthetic demo schedule."""
from streamlit.testing.v1 import AppTest


def test_app_runs_with_demo_data():
    at = AppTest.from_file("../app.py", default_timeout=120).run()
    # no upload -> landing page
    assert not at.exception
    toggle = next(t for t in at.sidebar.toggle if "demo" in t.label.lower())
    toggle.set_value(True).run()
    assert not at.exception, [e.value for e in at.exception]
    assert len(at.tabs) >= 10
    html = " ".join(m.value for m in at.markdown)
    for needed in ("Total activities", "Overall weighted progress", "Schedule variance", "Critical (open)", "DEMO-SYNTHETIC"):
        assert needed in html


def test_app_filters_do_not_crash():
    at = AppTest.from_file("../app.py", default_timeout=120).run()
    next(t for t in at.sidebar.toggle if "demo" in t.label.lower()).set_value(True).run()
    ms = {m.label: m for m in at.sidebar.multiselect}
    ms["WBS"].set_value(["Civil"]).run()
    assert not at.exception, [e.value for e in at.exception]
    ms = {m.label: m for m in at.sidebar.multiselect}
    ms["Activity status"].set_value(["In Progress"]).run()
    assert not at.exception, [e.value for e in at.exception]


def test_reset_filters_button_clears_selection():
    at = AppTest.from_file("../app.py", default_timeout=120).run()
    next(t for t in at.sidebar.toggle if "demo" in t.label.lower()).set_value(True).run()
    {m.label: m for m in at.sidebar.multiselect}["WBS"].set_value(["Civil"]).run()
    assert not at.exception
    reset = next(b for b in at.sidebar.button if "Reset" in b.label)
    reset.click().run()
    assert not at.exception, [e.value for e in at.exception]
    assert {m.label: m for m in at.sidebar.multiselect}["WBS"].value == []
    assert not any("Reset" in b.label for b in at.sidebar.button)
