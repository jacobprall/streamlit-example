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
| [`streamlit_app.py`](streamlit_app.py) | Thin UI: sidebar filters, compare toggle and date windows, KPI tiles with optional deltas, weekly trend charts, deploy log |
| [`metrics.py`](metrics.py) | Pure functions for the metrics, the weekly trend, KPI deltas and compare-window helpers. No Streamlit imports |
| [`data.py`](data.py) | Loads and validates the CSV |
| [`tests/`](tests) | pytest tests for `data.py`, `metrics.py` and an app smoke test |

Keep business logic in `metrics.py` (or another plain module) so it can be
tested without a browser. `streamlit_app.py` should only wire widgets to it.

## Compare windows

Turn on **Compare to another window** in the sidebar (off by default) to
compare two date ranges. Two range pickers appear, bounded by the first and
last deploy dates in the data:

- **Primary window** defaults to the last 30 days of data.
- **Comparison window** defaults to the 30 days immediately before that.

Both ranges are inclusive of their first and last day (internally they become
half-open UTC ranges). Both windows use the same Services and Environment
filters. Each KPI tile shows the primary-window value and a delta against the
comparison window:

| Metric | Delta | Better when |
|---|---|---|
| Deploy frequency | relative % change, e.g. `+12.5%` | higher (green when up) |
| Lead time for changes | relative % change | lower (green when down) |
| Change failure rate | difference in percentage points, e.g. `-3.0 pp` | lower (green when down) |
| Time to restore | relative % change | lower (green when down) |

Green always means better. A tile shows no delta when either window's value is
missing (`n/a`, e.g. no deploys or no incidents in the window) or, for the
relative metrics, when the comparison value is zero. A 0% change failure rate
baseline is a real rate, so it still gets a pp delta. A window with no deploys
shows `0.00 / day` for deploy frequency.

If a window ends before it starts, both windows are identical, or a range is
only half picked, the app shows a warning instead of the tiles. The weekly
charts and the deploy log show only the primary window.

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
