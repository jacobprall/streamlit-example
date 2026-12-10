import pandas as pd
import pytest

from metrics import (
    at_risk_services,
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


AT_RISK_COLUMNS = ["service", "deploys", "failures", "change_failure_rate", "time_to_restore_hours"]


def service_rows(service: str, total: int, failures: int, restore_hours: float | None = None) -> list[dict]:
    """``total`` deploys for ``service``, the first ``failures`` of them failed."""
    rows = []
    for i in range(total):
        deployed = pd.Timestamp("2026-11-02T10:00Z") + pd.Timedelta(hours=i)
        row = {
            "service": service,
            "created_at": (deployed - pd.Timedelta(hours=1)).isoformat(),
            "deployed_at": deployed.isoformat(),
            "status": "failed" if i < failures else "success",
        }
        if i < failures and restore_hours is not None:
            row["incident_resolved_at"] = (deployed + pd.Timedelta(hours=restore_hours * (i + 1))).isoformat()
        rows.append(row)
    return rows


def test_at_risk_threshold_is_strictly_above_fifteen_percent():
    deploys = make_deploys(service_rows("exact", 20, 3) + service_rows("above", 20, 4))
    result = at_risk_services(deploys)
    assert list(result.columns) == AT_RISK_COLUMNS
    assert list(result["service"]) == ["above"]
    assert result.loc[0, "deploys"] == 20
    assert result.loc[0, "failures"] == 4
    assert result.loc[0, "change_failure_rate"] == pytest.approx(0.2)


def test_at_risk_ignores_services_with_too_few_deploys():
    deploys = make_deploys(service_rows("tiny", 4, 4) + service_rows("five", 5, 1))
    result = at_risk_services(deploys)
    assert list(result["service"]) == ["five"]


def test_at_risk_sorts_by_rate_then_failures_then_name():
    deploys = make_deploys(
        service_rows("b-half", 10, 5)
        + service_rows("a-half", 10, 5)
        + service_rows("big-half", 20, 10)
        + service_rows("worst", 5, 4)
        + service_rows("low", 10, 2)
    )
    result = at_risk_services(deploys)
    assert list(result["service"]) == ["worst", "big-half", "a-half", "b-half", "low"]


def test_at_risk_of_healthy_or_empty_input_is_an_empty_frame_with_columns():
    healthy = make_deploys(service_rows("api", 20, 3) + service_rows("web", 10, 0))
    for frame in (healthy, healthy.iloc[0:0]):
        result = at_risk_services(frame)
        assert result.empty
        assert list(result.columns) == AT_RISK_COLUMNS


def test_at_risk_time_to_restore_is_the_median_per_service():
    deploys = make_deploys(service_rows("api", 10, 3, restore_hours=2.0) + service_rows("web", 10, 3))
    result = at_risk_services(deploys).set_index("service")
    # api incidents last 2h, 4h, 6h -> median 4h
    assert result.loc["api", "time_to_restore_hours"] == pytest.approx(4.0)
    assert result.loc["api", "time_to_restore_hours"] == pytest.approx(
        time_to_restore_hours(deploys[deploys["service"] == "api"])
    )
    assert pd.isna(result.loc["web", "time_to_restore_hours"])
