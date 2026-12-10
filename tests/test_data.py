import pandas as pd
import pytest

from data import DATA_PATH, REQUIRED_COLUMNS, VALID_STATUSES, load_deploys


def test_sample_data_loads_with_expected_shape():
    deploys = load_deploys()
    assert list(deploys.columns) == list(REQUIRED_COLUMNS)
    assert 200 <= len(deploys) <= 400
    assert 4 <= deploys["service"].nunique() <= 6
    assert set(deploys["env"]) == {"production", "staging"}
    assert set(deploys["status"]) <= set(VALID_STATUSES)


def test_timestamps_are_utc_and_ordered():
    deploys = load_deploys()
    assert str(deploys["deployed_at"].dt.tz) == "UTC"
    assert deploys["deployed_at"].is_monotonic_increasing
    assert (deploys["deployed_at"] >= deploys["created_at"]).all()
    span = deploys["deployed_at"].max() - deploys["deployed_at"].min()
    assert pd.Timedelta(days=80) <= span <= pd.Timedelta(days=95)


def test_every_bad_production_deploy_has_a_resolution_time():
    deploys = load_deploys()
    bad = deploys[(deploys["env"] == "production") & (deploys["status"] != "success")]
    assert not bad.empty
    assert bad["incident_resolved_at"].notna().all()
    assert (bad["incident_resolved_at"] > bad["deployed_at"]).all()


def test_missing_column_is_rejected(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("deploy_id,service\n1,api\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing columns"):
        load_deploys(path)


def test_unknown_status_is_rejected(tmp_path):
    lines = DATA_PATH.read_text(encoding="utf-8").splitlines()
    lines[1] = lines[1].replace(",success,", ",exploded,").replace(",failed,", ",exploded,")
    path = tmp_path / "bad.csv"
    path.write_text("\n".join(lines), encoding="utf-8")
    with pytest.raises(ValueError, match="unknown deploy status"):
        load_deploys(path)
