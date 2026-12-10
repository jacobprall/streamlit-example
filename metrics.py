"""Pure DORA metric functions. No Streamlit imports, so everything here is unit-testable."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

FAILED_STATUSES = ("failed", "rolled_back")
AT_RISK_THRESHOLD_PERCENT = 15
AT_RISK_MIN_DEPLOYS = 5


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


def at_risk_services(
    deploys: pd.DataFrame,
    threshold_percent: float = AT_RISK_THRESHOLD_PERCENT,
    min_deploys: int = AT_RISK_MIN_DEPLOYS,
) -> pd.DataFrame:
    """Services with at least ``min_deploys`` deploys and a change failure rate strictly above the threshold.

    Sorted by change failure rate descending, then failures descending, then service name.
    """
    columns = ["service", "deploys", "failures", "change_failure_rate", "time_to_restore_hours"]
    if deploys.empty:
        return pd.DataFrame(columns=columns)
    rows = []
    for service, group in deploys.groupby("service"):
        count = len(group)
        failures = int(group["status"].isin(FAILED_STATUSES).sum())
        if count < min_deploys or failures * 100 <= threshold_percent * count:
            continue
        rows.append(
            {
                "service": service,
                "deploys": count,
                "failures": failures,
                "change_failure_rate": failures / count,
                "time_to_restore_hours": time_to_restore_hours(group),
            }
        )
    if not rows:
        return pd.DataFrame(columns=columns)
    result = pd.DataFrame(rows, columns=columns)
    result = result.sort_values(
        ["change_failure_rate", "failures", "service"], ascending=[False, False, True]
    ).reset_index(drop=True)
    return result[columns]
