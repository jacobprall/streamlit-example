"""Pure DORA metric functions. No Streamlit imports, so everything here is unit-testable."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

FAILED_STATUSES = ("failed", "rolled_back")
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MIN_DEPLOYS_FOR_FAILURE_RATE = 5


@dataclass(frozen=True)
class Kpis:
    """The four DORA metrics for one slice of deploys."""

    deploys_per_day: float
    lead_time_hours: float | None
    change_failure_rate: float | None
    time_to_restore_hours: float | None


@dataclass(frozen=True)
class DeployPatterns:
    """Busiest weekday and the weekday with the highest change failure rate."""

    busiest_weekday: str | None
    busiest_weekday_deploys: int
    riskiest_weekday: str | None
    riskiest_weekday_failure_rate: float | None


def filter_deploys(
    deploys: pd.DataFrame,
    services: list[str] | None = None,
    env: str | None = "production",
    start: pd.Timestamp | None = None,
    end: pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Keep deploys for the given services and env, deployed in the half-open window [start, end)."""
    result = deploys
    if services is not None:
        result = result[result["service"].isin(services)]
    if env is not None:
        result = result[result["env"] == env]
    if start is not None:
        result = result[result["deployed_at"] >= start]
    if end is not None:
        result = result[result["deployed_at"] < end]
    return result


def deploy_frequency_per_day(deploys: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> float:
    """Successful deploys per calendar day across [start, end)."""
    days = (end - start).total_seconds() / 86400
    if days <= 0:
        raise ValueError("end must be after start")
    successful = deploys[deploys["status"] == "success"]
    return len(successful) / days


def lead_time_hours(deploys: pd.DataFrame) -> float | None:
    """Median hours from change created to deployed. None when there are no deploys."""
    if deploys.empty:
        return None
    hours = (deploys["deployed_at"] - deploys["created_at"]).dt.total_seconds() / 3600
    return float(hours.median())


def change_failure_rate(deploys: pd.DataFrame) -> float | None:
    """Share of deploys that failed or were rolled back (0.0 to 1.0). None when empty."""
    if deploys.empty:
        return None
    return float(deploys["status"].isin(FAILED_STATUSES).mean())


def time_to_restore_hours(deploys: pd.DataFrame) -> float | None:
    """Median hours from a bad deploy to its incident being resolved.

    Only failed or rolled-back deploys with an incident_resolved_at count.
    """
    incidents = deploys[deploys["status"].isin(FAILED_STATUSES) & deploys["incident_resolved_at"].notna()]
    if incidents.empty:
        return None
    hours = (incidents["incident_resolved_at"] - incidents["deployed_at"]).dt.total_seconds() / 3600
    return float(hours.median())


def kpi_summary(deploys: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> Kpis:
    """Compute all four DORA metrics for deploys already filtered to [start, end)."""
    return Kpis(
        deploys_per_day=deploy_frequency_per_day(deploys, start, end),
        lead_time_hours=lead_time_hours(deploys),
        change_failure_rate=change_failure_rate(deploys),
        time_to_restore_hours=time_to_restore_hours(deploys),
    )


def weekly_trend(deploys: pd.DataFrame) -> pd.DataFrame:
    """One row per ISO week (starting Monday) with deploy count, failure rate and median lead time."""
    columns = ["week", "deploys", "change_failure_rate", "lead_time_hours"]
    if deploys.empty:
        return pd.DataFrame(columns=columns)
    frame = deploys.assign(
        week=deploys["deployed_at"].dt.tz_localize(None).dt.to_period("W-SUN").dt.start_time,
        failed=deploys["status"].isin(FAILED_STATUSES),
        lead_hours=(deploys["deployed_at"] - deploys["created_at"]).dt.total_seconds() / 3600,
    )
    grouped = frame.groupby("week").agg(
        deploys=("deploy_id", "count"),
        change_failure_rate=("failed", "mean"),
        lead_time_hours=("lead_hours", "median"),
    )
    return grouped.reset_index()[columns]


def deploy_heatmap(deploys: pd.DataFrame) -> pd.DataFrame:
    """Deploy counts for every (weekday, UTC hour) pair: 168 rows, Monday first, hours 0 to 23."""
    grid = pd.MultiIndex.from_product([range(7), range(24)], names=["day", "hour"])
    if deploys.empty:
        counts = pd.Series(0, index=grid)
    else:
        day = deploys["deployed_at"].dt.dayofweek.rename("day")
        hour = deploys["deployed_at"].dt.hour.rename("hour")
        counts = deploys.groupby([day, hour]).size().reindex(grid, fill_value=0)
    frame = counts.rename("deploys").reset_index()
    return pd.DataFrame(
        {
            "weekday": [WEEKDAYS[int(d)] for d in frame["day"]],
            "hour": frame["hour"].astype(int).to_numpy(),
            "deploys": frame["deploys"].astype(int).to_numpy(),
        }
    )


def deploy_patterns_summary(deploys: pd.DataFrame) -> DeployPatterns:
    """Busiest weekday and riskiest weekday (min MIN_DEPLOYS_FOR_FAILURE_RATE deploys). Ties go to Monday first."""
    if deploys.empty:
        return DeployPatterns(None, 0, None, None)
    day = deploys["deployed_at"].dt.dayofweek.rename("day")
    failed = deploys["status"].isin(FAILED_STATUSES)
    by_day = failed.groupby(day).agg(["count", "mean"]).sort_index()
    busiest = int(by_day["count"].idxmax())
    qualifying = by_day[by_day["count"] >= MIN_DEPLOYS_FOR_FAILURE_RATE]
    if qualifying.empty:
        riskiest_name, riskiest_rate = None, None
    else:
        riskiest = int(qualifying["mean"].idxmax())
        riskiest_name = WEEKDAYS[riskiest]
        riskiest_rate = float(qualifying.loc[riskiest, "mean"])
    return DeployPatterns(
        busiest_weekday=WEEKDAYS[busiest],
        busiest_weekday_deploys=int(by_day.loc[busiest, "count"]),
        riskiest_weekday=riskiest_name,
        riskiest_weekday_failure_rate=riskiest_rate,
    )
