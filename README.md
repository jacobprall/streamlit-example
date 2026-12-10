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

## Layout

| File | Role |
|---|---|
| [`streamlit_app.py`](streamlit_app.py) | Thin UI: sidebar filters, KPI tiles, weekly trend charts, deploy patterns heatmap (weekday × UTC hour), deploy log |
| [`metrics.py`](metrics.py) | Pure functions for the metrics, the weekly trend and deploy patterns by weekday and hour (`deploy_heatmap`, `deploy_patterns_summary`). No Streamlit imports |
| [`data.py`](data.py) | Loads and validates the CSV |
| [`tests/`](tests) | pytest tests for `data.py`, `metrics.py` and an app smoke test |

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
