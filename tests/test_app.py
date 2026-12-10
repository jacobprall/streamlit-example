from datetime import date

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "streamlit_app.py"


def run_app() -> AppTest:
    return AppTest.from_file(str(APP), default_timeout=30).run()


def test_app_shows_the_four_dora_tiles():
    at = run_app()
    assert len(at.exception) == 0
    labels = [metric.label for metric in at.metric]
    assert labels == [
        "Deploy frequency",
        "Lead time for changes",
        "Change failure rate",
        "Time to restore",
    ]


def test_service_selector_defaults_to_every_service():
    at = run_app()
    selector = at.multiselect[0]
    assert selector.label == "Services"
    assert len(selector.value) >= 4


def test_empty_selection_shows_a_hint_instead_of_crashing():
    at = run_app()
    at.multiselect[0].set_value([]).run()
    assert len(at.exception) == 0
    assert len(at.metric) == 0
    assert "Select at least one service" in at.info[0].value


def test_compare_toggle_is_off_by_default():
    at = run_app()
    toggle = at.toggle[0]
    assert toggle.label == "Compare to another window"
    assert toggle.value is False
    assert len(at.date_input) == 0


def test_compare_mode_shows_deltas_on_every_tile():
    at = run_app()
    at.toggle[0].set_value(True).run()
    assert len(at.exception) == 0
    assert [d.label for d in at.date_input] == ["Primary window", "Comparison window"]
    assert tuple(at.date_input[0].value) == (date(2026, 11, 8), date(2026, 12, 7))
    assert tuple(at.date_input[1].value) == (date(2026, 10, 9), date(2026, 11, 7))
    labels = [metric.label for metric in at.metric]
    assert labels == [
        "Deploy frequency",
        "Lead time for changes",
        "Change failure rate",
        "Time to restore",
    ]
    for metric in at.metric:
        assert metric.delta


def test_identical_windows_show_a_warning_instead_of_deltas():
    at = run_app()
    at.toggle[0].set_value(True).run()
    same = (date(2026, 11, 8), date(2026, 12, 7))
    at.date_input[0].set_value(same)
    at.date_input[1].set_value(same)
    at.run()
    assert len(at.exception) == 0
    assert len(at.metric) == 0
    assert "same" in at.warning[0].value
