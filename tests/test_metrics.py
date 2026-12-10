import pandas as pd
import pytest

from metrics import (
    DeployPatterns,
    change_failure_rate,
    deploy_frequency_per_day,
    deploy_heatmap,
    deploy_patterns_summary,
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


def empty_deploys() -> pd.DataFrame:
    return make_deploys(
        [{"created_at": "2026-11-02T08:00Z", "deployed_at": "2026-11-02T10:00Z", "status": "success"}]
    ).iloc[0:0]


def deploys_on(day: str, statuses: list[str]) -> list[dict]:
    """One deploy per status on the given date, at distinct hours."""
    return [
        {"created_at": f"{day}T00:00Z", "deployed_at": f"{day}T{10 + i:02d}:00Z", "status": status}
        for i, status in enumerate(statuses)
    ]


def test_deploy_heatmap_is_a_full_grid_with_counts(week_of_deploys):
    grid = deploy_heatmap(week_of_deploys)
    assert list(grid.columns) == ["weekday", "hour", "deploys"]
    assert len(grid) == 168
    assert (grid.iloc[0]["weekday"], grid.iloc[0]["hour"]) == ("Monday", 0)
    assert (grid.iloc[-1]["weekday"], grid.iloc[-1]["hour"]) == ("Sunday", 23)
    assert grid["deploys"].sum() == 4
    cells = grid.set_index(["weekday", "hour"])["deploys"]
    assert cells[("Monday", 10)] == 1
    assert cells[("Sunday", 3)] == 0


def test_deploy_heatmap_buckets_by_utc_weekday_and_hour():
    deploys = make_deploys(
        [{"created_at": "2026-11-06T10:00Z", "deployed_at": "2026-11-06T16:30Z", "status": "success"}]
    )
    cells = deploy_heatmap(deploys).set_index(["weekday", "hour"])["deploys"]
    assert cells[("Friday", 16)] == 1
    assert cells.sum() == 1


def test_deploy_heatmap_of_nothing_is_all_zeros():
    grid = deploy_heatmap(empty_deploys())
    assert len(grid) == 168
    assert list(grid.columns) == ["weekday", "hour", "deploys"]
    assert (grid["deploys"] == 0).all()


def test_patterns_summary_normal_case():
    deploys = make_deploys(
        deploys_on("2026-11-06", ["failed", "failed", "success", "success", "success", "success"])
        + deploys_on("2026-11-03", ["rolled_back", "success", "success", "success", "success"])
    )
    patterns = deploy_patterns_summary(deploys)
    assert patterns.busiest_weekday == "Friday"
    assert patterns.busiest_weekday_deploys == 6
    assert patterns.riskiest_weekday == "Friday"
    assert patterns.riskiest_weekday_failure_rate == pytest.approx(1 / 3)


def test_patterns_summary_ignores_weekdays_under_five_deploys():
    deploys = make_deploys(
        deploys_on("2026-11-04", ["failed"] * 4)
        + deploys_on("2026-11-02", ["failed", "success", "success", "success", "success"])
    )
    patterns = deploy_patterns_summary(deploys)
    assert patterns.riskiest_weekday == "Monday"
    assert patterns.riskiest_weekday_failure_rate == pytest.approx(0.2)

    few = make_deploys(deploys_on("2026-11-04", ["failed"] * 4) + deploys_on("2026-11-05", ["success"] * 2))
    patterns = deploy_patterns_summary(few)
    assert patterns.busiest_weekday == "Wednesday"
    assert patterns.busiest_weekday_deploys == 4
    assert patterns.riskiest_weekday is None
    assert patterns.riskiest_weekday_failure_rate is None


def test_patterns_summary_ties_go_to_earliest_weekday():
    statuses = ["failed", "success", "success", "success", "success"]
    deploys = make_deploys(deploys_on("2026-11-05", statuses) + deploys_on("2026-11-03", statuses))
    patterns = deploy_patterns_summary(deploys)
    assert patterns.busiest_weekday == "Tuesday"
    assert patterns.busiest_weekday_deploys == 5
    assert patterns.riskiest_weekday == "Tuesday"
    assert patterns.riskiest_weekday_failure_rate == pytest.approx(0.2)


def test_patterns_summary_of_nothing():
    assert deploy_patterns_summary(empty_deploys()) == DeployPatterns(None, 0, None, None)
