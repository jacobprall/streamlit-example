"""Loading and validating the deploy history."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

DATA_PATH = Path(__file__).resolve().parent / "data" / "deploys.csv"

REQUIRED_COLUMNS = (
    "deploy_id",
    "service",
    "env",
    "commit_sha",
    "created_at",
    "deployed_at",
    "status",
    "incident_resolved_at",
)
VALID_STATUSES = ("success", "failed", "rolled_back")
TIMESTAMP_COLUMNS = ("created_at", "deployed_at", "incident_resolved_at")


def load_deploys(path: Path | str = DATA_PATH) -> pd.DataFrame:
    """Read the deploy CSV into a DataFrame with timezone-aware UTC timestamps.

    Raises ValueError when a required column is missing or a status is unknown.
    """
    frame = pd.read_csv(path)
    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"deploys file is missing columns: {', '.join(missing)}")

    unknown = sorted(set(frame["status"]) - set(VALID_STATUSES))
    if unknown:
        raise ValueError(f"unknown deploy status: {', '.join(unknown)}")

    for column in TIMESTAMP_COLUMNS:
        frame[column] = pd.to_datetime(frame[column], utc=True)
    return frame.sort_values("deployed_at").reset_index(drop=True)
