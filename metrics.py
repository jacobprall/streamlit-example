"""Pure DORA metric functions. No Streamlit imports, so everything here is unit-testable."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd

FAILED_STATUSES = ("failed", "rolled_back")


@dataclass(frozen=True)
class Kpis:
    """The four DORA metrics for one slice of deploys."""

    deploys_per_day: float
    lead_time_hours: float | None
    change_failure_rate: float | None
    time_to_restore_hours: float | None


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


@dataclass(frozen=True)
class KpiDeltas:
    """Change in each DORA metric from a comparison window to a primary window.

    deploys_per_day, lead_time_hours and time_to_restore_hours are relative changes
    (0.125 means +12.5%). change_failure_rate is an absolute difference in rate
    (0.05 means +5 percentage points). None means no meaningful delta.
    """

    deploys_per_day: float | None
    lead_time_hours: float | None
    change_failure_rate: float | None
    time_to_restore_hours: float | None


def relative_change(current: float | None, baseline: float | None) -> float | None:
    """(current - baseline) / baseline, or None if either is missing or the baseline is 0."""
    if current is None or baseline is None or baseline == 0:
        return None
    return (current - baseline) / baseline


def absolute_change(current: float | None, baseline: float | None) -> float | None:
    """current - baseline, or None if either is missing."""
    if current is None or baseline is None:
        return None
    return current - baseline


def kpi_deltas(primary: Kpis, comparison: Kpis) -> KpiDeltas:
    """Deltas of the primary window against the comparison window."""
    return KpiDeltas(
        deploys_per_day=relative_change(primary.deploys_per_day, comparison.deploys_per_day),
        lead_time_hours=relative_change(primary.lead_time_hours, comparison.lead_time_hours),
        change_failure_rate=absolute_change(primary.change_failure_rate, comparison.change_failure_rate),
        time_to_restore_hours=relative_change(primary.time_to_restore_hours, comparison.time_to_restore_hours),
    )


def date_window(first_day: date, last_day: date) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Convert an inclusive date range to the half-open UTC range [first_day, last_day + 1 day)."""
    start = pd.Timestamp(first_day, tz="UTC")
    end = pd.Timestamp(last_day, tz="UTC") + pd.Timedelta(days=1)
    return start, end


def default_compare_windows(
    first_day: date, last_day: date, days: int = 30
) -> tuple[tuple[date, date], tuple[date, date]]:
    """Primary = the last `days` days of data; comparison = the `days` days before it.

    Starts are clamped to be no earlier than first_day.
    """
    primary_start = last_day - timedelta(days=days - 1)
    comparison_start = primary_start - timedelta(days=days)
    comparison_end = primary_start - timedelta(days=1)
    primary = (max(primary_start, first_day), last_day)
    comparison = (max(comparison_start, first_day), comparison_end)
    return primary, comparison


def window_problem(primary: tuple[date, date], comparison: tuple[date, date]) -> str | None:
    """A message describing why the two inclusive date windows can't be compared, or None."""
    if primary[1] < primary[0]:
        return "Primary window ends before it starts."
    if comparison[1] < comparison[0]:
        return "Comparison window ends before it starts."
    if tuple(primary) == tuple(comparison):
        return "The primary and comparison windows are the same; pick different dates to see a change."
    return None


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
