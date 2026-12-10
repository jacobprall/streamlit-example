"""Pure CSV export helpers for the deploy log. No Streamlit imports."""

from __future__ import annotations

from collections.abc import Iterable

import pandas as pd

from data import REQUIRED_COLUMNS, TIMESTAMP_COLUMNS

TIMESTAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def deploys_to_csv(deploys: pd.DataFrame) -> bytes:
    """UTF-8 CSV of the deploys in deploy-log order (newest first), with UTC ISO 8601 timestamps."""
    frame = deploys[list(REQUIRED_COLUMNS)].sort_values("deployed_at", ascending=False).copy()
    for column in TIMESTAMP_COLUMNS:
        frame[column] = frame[column].dt.tz_convert("UTC").dt.strftime(TIMESTAMP_FORMAT)
    return frame.to_csv(index=False, na_rep="").encode("utf-8")


def export_filename(
    env: str,
    services: Iterable[str],
    all_services: Iterable[str],
    start: pd.Timestamp,
    end: pd.Timestamp,
) -> str:
    """File name describing the export, e.g. deploys_production_all-services_2026-09-09_to_2026-12-07.csv.

    ``end`` is exclusive, so the name shows the last included day.
    """
    services = list(services)
    scope = "all-services" if set(services) == set(all_services) else f"{len(services)}-services"
    last_day = end - pd.Timedelta(days=1)
    return f"deploys_{env}_{scope}_{start:%Y-%m-%d}_to_{last_day:%Y-%m-%d}.csv"
