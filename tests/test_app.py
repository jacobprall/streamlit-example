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


def test_app_shows_at_risk_section_and_download_button():
    at = run_app()
    assert len(at.exception) == 0
    assert "At-risk services" in [subheader.value for subheader in at.subheader]
    assert len(at.get("download_button")) == 1


def test_app_shows_a_message_when_no_service_is_at_risk():
    from data import load_deploys
    from metrics import at_risk_services, filter_deploys

    at = run_app()
    env = at.selectbox[0].value
    services = at.multiselect[0].value
    expected_empty = at_risk_services(filter_deploys(load_deploys(), services=services, env=env)).empty
    messages = [element.value for element in at.success]
    if expected_empty:
        assert any("No service is above 15%" in message for message in messages)
    else:
        assert not any("No service is above" in message for message in messages)
