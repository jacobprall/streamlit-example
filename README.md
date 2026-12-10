# Engineering Metrics dashboard

A small Streamlit app that shows the four DORA metrics for a fleet of services,
computed from a sample deploy history:

| Metric | How it is computed here |
|---|---|
| Deploy frequency | successful deploys per day over the selected window |
| Lead time for changes | median hours from change created to deployed |
| Change failure rate | share of deploys that failed or were rolled back |
| Time to restore | median hours from a bad deploy to its incident being resolved |

The data is synthetic: about 325 deploys across 6 services over 90 days, in
[`data/deploys.csv`](data/deploys.csv). Columns: `deploy_id`, `service`, `env`
(`production` or `staging`), `commit_sha`, `created_at`, `deployed_at`,
`status` (`success`, `failed`, `rolled_back`) and `incident_resolved_at`
(set for bad production deploys). All timestamps are UTC.

## Features

Both features follow the sidebar's service and environment filters and cover
the full data range.

- **Download CSV.** Exports the filtered deploy log: same rows and order as the
  log (newest `deployed_at` first) and the same columns as the raw data
  (`deploy_id,service,env,commit_sha,created_at,deployed_at,status,incident_resolved_at`).
  Timestamps are UTC in `YYYY-MM-DDTHH:MM:SSZ` format, and a missing
  `incident_resolved_at` is an empty field. The file name describes the
  contents, for example
  `deploys_production_all-services_2026-09-09_to_2026-12-07.csv` (or
  `<n>-services` for a partial selection; the end date is the last day
  included).
- **At-risk services.** A table of services whose change failure rate is
  strictly above 15% and that have at least 5 deploys, sorted by change
  failure rate (worst first), then by failures, then by name. It also shows the
  median time to restore (n/a without resolved incidents, e.g. in staging).
  When no service qualifies, a message is shown instead of an empty table.
  The threshold and minimum are the constants `AT_RISK_THRESHOLD_PERCENT` and
  `AT_RISK_MIN_DEPLOYS` in `metrics.py`.

## Layout

| File | Role |
|---|---|
| [`streamlit_app.py`](streamlit_app.py) | Thin UI: sidebar filters, KPI tiles, weekly trend charts, at-risk services table, CSV download, deploy log |
| [`metrics.py`](metrics.py) | Pure functions for the metrics, the weekly trend and at-risk services. No Streamlit imports |
| [`export.py`](export.py) | Pure CSV export helpers for the deploy log and its file name. No Streamlit imports |
| [`data.py`](data.py) | Loads and validates the CSV |
| [`tests/`](tests) | pytest tests for `data.py`, `metrics.py`, `export.py` and an app smoke test |

Keep business logic in `metrics.py` (or another plain module) so it can be
tested without a browser. `streamlit_app.py` should only wire widgets to it.

## Run the app

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run streamlit_app.py
```

## Verify

```bash
python -m pip install -r requirements-dev.txt
python -m ruff check . && python -m pytest -q
```

Ruff is limited to syntax and pyflakes errors (`E9`, `F` in
[`pyproject.toml`](pyproject.toml)), so the gate catches broken code without
failing a demo patch on formatting. At minimum, every Python file must compile:
`python -m py_compile streamlit_app.py`.

This repository is the demo target for
[pydantic-software-factory](https://github.com/render-examples/pydantic-software-factory).
The factory's verify command compiles `streamlit_app.py`, then opens a draft
pull request.
