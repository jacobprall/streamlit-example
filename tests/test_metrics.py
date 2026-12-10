from datetime import date

import pandas as pd
import pytest

from metrics import (
    Kpis,
    absolute_change,
    date_window,
    default_compare_windows,
    kpi_deltas,
    relative_change,
    window_problem,
    change_failure_rate,
    deploy_frequency_per_day,
    filter_deploys,
    kpi_summary,
    lead_time_hours,
    time_to_restore_hours,
    weekly_trend,
)

UTC = "UTC"


def ts(value: str) -> pd.Timestamp:
    return pd.Timestamp(value, tz=UTC)


def make_deploys(rows: list[dict]) -> pd.DataFrame:
    defaults = {"service": "api", "env": "production", "commit_sha": "abc1234", "incident_resolved_at": pd.NaT}
    frame = pd.DataFrame([{**defaults, **row} for row in rows])
    frame["deploy_id"] = [f"dep-{i}" for i in range(len(frame))]
    for column in ("created_at", "deployed_at", "incident_resolved_at"):
        frame[column] = pd.to_datetime(frame[column], utc=True)
    return frame


@pytest.fixture
def week_of_deploys() -> pd.DataFrame:
    return make_deploys(
        [
            {"created_at": "2026-11-02T08:00Z", "deployed_at": "2026-11-02T10:00Z", "status": "success"},
            {"created_at": "2026-11-03T06:00Z", "deployed_at": "2026-11-03T12:00Z", "status": "success"},
            {
                "created_at": "2026-11-04T00:00Z",
                "deployed_at": "2026-11-04T10:00Z",
                "status": "failed",
                "incident_resolved_at": "2026-11-04T12:00Z",
            },
            {
                "service": "web",
                "created_at": "2026-11-05T09:00Z",
                "deployed_at": "2026-11-05T10:00Z",
                "status": "rolled_back",
                "incident_resolved_at": "2026-11-05T14:00Z",
            },
        ]
    )


def test_deploy_frequency_counts_only_successful_deploys(week_of_deploys):
    rate = deploy_frequency_per_day(week_of_deploys, ts("2026-11-02"), ts("2026-11-09"))
    assert rate == pytest.approx(2 / 7)


def test_deploy_frequency_rejects_an_empty_window(week_of_deploys):
    with pytest.raises(ValueError):
        deploy_frequency_per_day(week_of_deploys, ts("2026-11-02"), ts("2026-11-02"))


def test_lead_time_is_the_median_in_hours(week_of_deploys):
    # lead times: 2h, 6h, 10h, 1h -> median is (2 + 6) / 2
    assert lead_time_hours(week_of_deploys) == pytest.approx(4.0)


def test_change_failure_rate_counts_failed_and_rolled_back(week_of_deploys):
    assert change_failure_rate(week_of_deploys) == pytest.approx(0.5)


def test_time_to_restore_is_the_median_of_incidents(week_of_deploys):
    # incidents last 2h and 4h
    assert time_to_restore_hours(week_of_deploys) == pytest.approx(3.0)


def test_empty_input_gives_none_not_an_error():
    empty = make_deploys(
        [{"created_at": "2026-11-02T08:00Z", "deployed_at": "2026-11-02T10:00Z", "status": "success"}]
    ).iloc[0:0]
    assert lead_time_hours(empty) is None
    assert change_failure_rate(empty) is None
    assert time_to_restore_hours(empty) is None


def test_filter_by_service_env_and_half_open_window(week_of_deploys):
    only_api = filter_deploys(week_of_deploys, services=["api"])
    assert set(only_api["service"]) == {"api"}

    staging = filter_deploys(week_of_deploys, env="staging")
    assert staging.empty

    window = filter_deploys(week_of_deploys, start=ts("2026-11-03T12:00Z"), end=ts("2026-11-05T10:00Z"))
    assert list(window["status"]) == ["success", "failed"]


def test_kpi_summary_bundles_all_four_metrics(week_of_deploys):
    kpis = kpi_summary(week_of_deploys, ts("2026-11-02"), ts("2026-11-09"))
    assert kpis.deploys_per_day == pytest.approx(2 / 7)
    assert kpis.lead_time_hours == pytest.approx(4.0)
    assert kpis.change_failure_rate == pytest.approx(0.5)
    assert kpis.time_to_restore_hours == pytest.approx(3.0)


def test_weekly_trend_groups_by_week_starting_monday():
    deploys = make_deploys(
        [
            {"created_at": "2026-11-01T10:00Z", "deployed_at": "2026-11-01T12:00Z", "status": "success"},  # Sunday
            {"created_at": "2026-11-02T10:00Z", "deployed_at": "2026-11-02T12:00Z", "status": "success"},  # Monday
            {
                "created_at": "2026-11-03T08:00Z",
                "deployed_at": "2026-11-03T12:00Z",
                "status": "failed",
                "incident_resolved_at": "2026-11-03T13:00Z",
            },
        ]
    )
    trend = weekly_trend(deploys)
    assert list(trend["week"]) == [pd.Timestamp("2026-10-26"), pd.Timestamp("2026-11-02")]
    assert list(trend["deploys"]) == [1, 2]
    assert list(trend["change_failure_rate"]) == [0.0, 0.5]
    assert list(trend["lead_time_hours"]) == [2.0, 3.0]


def test_weekly_trend_of_nothing_is_an_empty_frame_with_columns():
    empty = make_deploys(
        [{"created_at": "2026-11-02T08:00Z", "deployed_at": "2026-11-02T10:00Z", "status": "success"}]
    ).iloc[0:0]
    trend = weekly_trend(empty)
    assert trend.empty
    assert list(trend.columns) == ["week", "deploys", "change_failure_rate", "lead_time_hours"]


def test_kpi_deltas_improvement():
    baseline = Kpis(deploys_per_day=2.0, lead_time_hours=10.0, change_failure_rate=0.2, time_to_restore_hours=4.0)
    current = Kpis(deploys_per_day=2.5, lead_time_hours=8.0, change_failure_rate=0.1, time_to_restore_hours=3.0)
    deltas = kpi_deltas(current, baseline)
    assert deltas.deploys_per_day == pytest.approx(0.25)
    assert deltas.lead_time_hours == pytest.approx(-0.2)
    assert deltas.change_failure_rate == pytest.approx(-0.1)
    assert deltas.time_to_restore_hours == pytest.approx(-0.25)


def test_kpi_deltas_regression_uses_percentage_points_for_failure_rate():
    baseline = Kpis(deploys_per_day=2.0, lead_time_hours=10.0, change_failure_rate=0.10, time_to_restore_hours=4.0)
    current = Kpis(deploys_per_day=1.0, lead_time_hours=15.0, change_failure_rate=0.25, time_to_restore_hours=6.0)
    deltas = kpi_deltas(current, baseline)
    assert deltas.change_failure_rate == pytest.approx(0.15)
    assert deltas.deploys_per_day == pytest.approx(-0.5)
    assert deltas.lead_time_hours == pytest.approx(0.5)
    assert deltas.time_to_restore_hours == pytest.approx(0.5)


def test_zero_baseline():
    assert relative_change(1.0, 0.0) is None
    assert absolute_change(0.05, 0.0) == pytest.approx(0.05)
    baseline = Kpis(deploys_per_day=0.0, lead_time_hours=0.0, change_failure_rate=0.0, time_to_restore_hours=0.0)
    current = Kpis(deploys_per_day=1.0, lead_time_hours=2.0, change_failure_rate=0.05, time_to_restore_hours=1.0)
    deltas = kpi_deltas(current, baseline)
    assert deltas.deploys_per_day is None
    assert deltas.lead_time_hours is None
    assert deltas.time_to_restore_hours is None
    assert deltas.change_failure_rate == pytest.approx(0.05)


def test_missing_baseline_or_current_gives_no_delta():
    full = Kpis(deploys_per_day=1.0, lead_time_hours=2.0, change_failure_rate=0.1, time_to_restore_hours=3.0)
    missing = Kpis(deploys_per_day=1.0, lead_time_hours=None, change_failure_rate=None, time_to_restore_hours=None)
    for deltas in (kpi_deltas(full, missing), kpi_deltas(missing, full)):
        assert deltas.lead_time_hours is None
        assert deltas.change_failure_rate is None
        assert deltas.time_to_restore_hours is None
        assert deltas.deploys_per_day == pytest.approx(0.0)
    assert relative_change(None, 1.0) is None
    assert absolute_change(None, 0.1) is None


def test_window_with_no_data(week_of_deploys):
    start, end = ts("2026-12-01"), ts("2026-12-08")
    empty = filter_deploys(week_of_deploys, start=start, end=end)
    empty_kpis = kpi_summary(empty, start, end)
    populated = kpi_summary(week_of_deploys, ts("2026-11-02"), ts("2026-11-09"))
    deltas = kpi_deltas(empty_kpis, populated)
    assert empty_kpis.deploys_per_day == 0.0
    assert deltas.deploys_per_day == pytest.approx(-1.0)
    assert deltas.lead_time_hours is None
    assert deltas.change_failure_rate is None
    assert deltas.time_to_restore_hours is None


def test_date_window_is_half_open_utc():
    assert date_window(date(2026, 11, 2), date(2026, 11, 8)) == (ts("2026-11-02"), ts("2026-11-09"))


def test_default_compare_windows():
    primary, comparison = default_compare_windows(date(2026, 9, 9), date(2026, 12, 7))
    assert primary == (date(2026, 11, 8), date(2026, 12, 7))
    assert comparison == (date(2026, 10, 9), date(2026, 11, 7))


def test_default_compare_windows_clamps_to_first_day():
    primary, comparison = default_compare_windows(date(2026, 10, 20), date(2026, 12, 7))
    assert primary == (date(2026, 11, 8), date(2026, 12, 7))
    assert comparison == (date(2026, 10, 20), date(2026, 11, 7))
    primary, _ = default_compare_windows(date(2026, 11, 20), date(2026, 12, 7))
    assert primary == (date(2026, 11, 20), date(2026, 12, 7))


def test_window_problem():
    primary = (date(2026, 11, 8), date(2026, 12, 7))
    comparison = (date(2026, 10, 9), date(2026, 11, 7))
    assert window_problem(primary, comparison) is None
    assert window_problem((date(2026, 12, 7), date(2026, 11, 8)), comparison)
    assert window_problem(primary, (date(2026, 11, 7), date(2026, 10, 9)))
    assert "same" in window_problem(primary, primary)
