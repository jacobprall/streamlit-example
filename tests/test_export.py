import io
import re

import pandas as pd

from data import load_deploys
from export import deploys_to_csv, export_filename
from metrics import filter_deploys

HEADER = "deploy_id,service,env,commit_sha,created_at,deployed_at,status,incident_resolved_at"
TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def read_csv(data: bytes) -> pd.DataFrame:
    return pd.read_csv(io.BytesIO(data), dtype=str, keep_default_na=False)


def test_csv_has_the_log_columns_rows_and_order():
    deploys = load_deploys()
    filtered = filter_deploys(deploys, services=["web-storefront", "notifications-worker"], env="staging")
    data = deploys_to_csv(filtered)
    text = data.decode("utf-8")
    assert text.splitlines()[0] == HEADER
    parsed = read_csv(data)
    expected = filtered.sort_values("deployed_at", ascending=False)["deploy_id"]
    assert list(parsed["deploy_id"]) == list(expected)


def test_csv_timestamps_are_iso_utc_and_missing_values_are_empty():
    filtered = filter_deploys(load_deploys(), env="staging")
    parsed = read_csv(deploys_to_csv(filtered))
    for column in ("created_at", "deployed_at"):
        assert all(TIMESTAMP_RE.match(value) for value in parsed[column])
    resolved = parsed["incident_resolved_at"]
    assert all(value == "" or TIMESTAMP_RE.match(value) for value in resolved)
    assert (resolved[parsed["status"] == "success"] == "").all()


def test_csv_follows_the_filters():
    deploys = load_deploys()
    production = deploys_to_csv(filter_deploys(deploys, env="production"))
    staging = deploys_to_csv(filter_deploys(deploys, env="staging"))
    assert production != staging
    assert set(read_csv(production)["env"]) == {"production"}
    assert set(read_csv(staging)["env"]) == {"staging"}

    one_service = deploys_to_csv(filter_deploys(deploys, services=["web-storefront"], env="production"))
    assert one_service != production
    assert set(read_csv(one_service)["service"]) == {"web-storefront"}


def test_export_filename_describes_the_scope():
    start = pd.Timestamp("2026-09-09", tz="UTC")
    end = pd.Timestamp("2026-12-08", tz="UTC")
    services = ["a", "b", "c"]
    assert (
        export_filename("production", ["c", "a", "b"], services, start, end)
        == "deploys_production_all-services_2026-09-09_to_2026-12-07.csv"
    )
    assert export_filename("staging", ["a", "b"], services, start, end) == "deploys_staging_2-services_2026-09-09_to_2026-12-07.csv"
