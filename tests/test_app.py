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


def test_app_shows_deploy_patterns():
    at = run_app()
    assert len(at.exception) == 0
    subheaders = [subheader.value for subheader in at.subheader]
    assert "Deploy patterns" in subheaders
    assert subheaders.index("Deploy patterns") > subheaders.index("Weekly trend")
    assert any(caption.value.startswith("Busiest weekday:") for caption in at.caption)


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
