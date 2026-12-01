# Streamlit spiral demo

A small Streamlit app that plots an Archimedean spiral. The geometry lives in
[`spiral.py`](spiral.py). [`streamlit_app.py`](streamlit_app.py) only wires the
sliders and the Altair chart to that module, so the same rules can be tested
without a browser.

This repository is the demo target for
[pydantic-software-factory](https://github.com/render-examples/pydantic-software-factory).
The factory opens a draft pull request only after the verify command below
passes.

## Run the app

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run streamlit_app.py
```

The chart matches the original demo: the radius is `index / total_points`
(the curve stops just inside the unit circle), turns are
`total_points / num_turns` samples wide, and the angle increases
counterclockwise from the positive x-axis.

## Verify

Install the pinned test tools, then run this from the repository root:

```bash
python -m pip install -r requirements-dev.txt
python -m ruff check . && python -m pytest -q
```

That is the only verify command. It is headless, offline once the requirements
are installed, and should finish in a few seconds. `requirements-dev.txt`
includes `requirements.txt` and pins pytest, ruff, and pyarrow. Runtime
dependencies in `requirements.txt` stay pinned for a normal `pip install` of
the app.

Ruff is limited to syntax and pyflakes errors (`E9`, `F` in
[`pyproject.toml`](pyproject.toml)), so the gate catches broken code without
failing a demo patch on formatting.

The factory sandbox does not put the project virtualenv on `PATH`. Runner
commands use `/opt/factory/venv/bin/python`, which does not have pytest.
Install `requirements-dev.txt` into the existing project virtualenv and call
that interpreter. No new egress hosts and no extra apt packages: `uv` and
Python 3.12 are already on the sandbox image, and `pypi.org` plus
`files.pythonhosted.org` are already allowed. In `factory_config.py`, the
`jacobprall/streamlit-example` entry becomes:

```python
install=(
    "uv venv /opt/factory/scratch/home/project-venv && "
    "uv pip install --python /opt/factory/scratch/home/project-venv/bin/python "
    "-r requirements-dev.txt"
),
verify=(
    "/opt/factory/scratch/home/project-venv/bin/python -m ruff check . && "
    "/opt/factory/scratch/home/project-venv/bin/python -m pytest -q",
),
```

`requirements-dev.txt` includes `requirements.txt`, so the app dependencies
are still installed. `requirements*.txt` is part of the snapshot lockfile
hash, and a changed `install` string is re-run on the next sandbox open.

The tests in [`tests/`](tests) lock the spiral contract:

- point count, the origin, a strictly increasing radius, and the unit disk
- fractional turn width (`points_per_turn`), including uneven counts such as
  5 points and 2 turns
- counterclockwise orientation and the last point stopping short of radius 1
- the Streamlit app rendering that chart from `spiral_points`, headlessly
