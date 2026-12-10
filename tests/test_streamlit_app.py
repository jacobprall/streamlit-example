"""Headless run of the Streamlit app.

AppTest executes ``streamlit_app.py`` in process, so this checks the sliders
and the Altair chart without a browser or a network.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pyarrow as pa
import pytest
from streamlit.testing.v1 import AppTest

from spiral import (
    CHART_HEIGHT,
    CHART_WIDTH,
    DEFAULT_POINTS,
    DEFAULT_TURNS,
    MAX_POINTS,
    MAX_TURNS,
    MIN_POINTS,
    MIN_TURNS,
    POINT_COLOR,
    POINT_OPACITY,
    spiral_points,
)

APP = Path(__file__).resolve().parents[1] / "streamlit_app.py"

logging.getLogger("streamlit").setLevel(logging.ERROR)


def test_app_renders_the_default_spiral():
    at = _run()
    assert len(at.exception) == 0
    assert [(slider.label, slider.value, slider.min, slider.max) for slider in at.slider] == [
        ("Number of points in spiral", DEFAULT_POINTS, MIN_POINTS, MAX_POINTS),
        ("Number of turns in spiral", DEFAULT_TURNS, MIN_TURNS, MAX_TURNS),
    ]
    assert "Welcome to Streamlit" in at.markdown[0].value
    assert "spiral_points" in at.code[0].value

    spec = json.loads(at.get("vega_lite_chart")[0].proto.spec)
    assert spec["mark"] == {"type": "circle", "color": POINT_COLOR, "opacity": POINT_OPACITY}
    assert spec["height"] == CHART_HEIGHT
    assert spec["width"] == CHART_WIDTH
    assert spec["encoding"]["x"]["field"] == "x"
    assert spec["encoding"]["y"]["field"] == "y"

    frame = _chart_frame(at)
    assert list(frame.columns) == ["x", "y"]
    assert len(frame) == DEFAULT_POINTS
    assert frame.iloc[0].tolist() == [0.0, 0.0]


def test_app_chart_follows_the_sliders():
    at = _run()
    at.slider[0].set_value(8)
    at.slider[1].set_value(2)
    at.run()
    assert len(at.exception) == 0
    assert at.slider[0].value == 8
    assert at.slider[1].value == 2

    frame = _chart_frame(at)
    expected = spiral_points(8, 2)
    assert len(frame) == len(expected)
    for row, point in zip(frame.itertuples(index=False), expected, strict=True):
        assert row.x == pytest.approx(point.x)
        assert row.y == pytest.approx(point.y)


def test_app_shows_version_caption_under_title():
    at = _run()
    assert len(at.exception) == 0
    assert [caption.value for caption in at.caption] == ["Spiral demo v1"]

    heading, intro = at.markdown[0], at.markdown[1]
    assert "Welcome to Streamlit" in heading.value
    assert "docs.streamlit.io" in intro.value
    assert "discuss.streamlit.io" in intro.value
    assert "In the meantime" in intro.value

    order = list(at.main)
    positions = [
        _index_of(order, heading),
        _index_of(order, at.caption[0]),
        _index_of(order, intro),
        _index_of(order, at.slider[0]),
    ]
    assert positions == sorted(positions)
    assert len(set(positions)) == len(positions)

    assert "st.caption" not in at.code[0].value


def _index_of(elements, target) -> int:
    for index, element in enumerate(elements):
        if element is target:
            return index
    raise AssertionError(f"element not found in render order: {target!r}")


def _run() -> AppTest:
    return AppTest.from_file(str(APP), default_timeout=30).run()


def _chart_frame(at: AppTest):
    charts = at.get("vega_lite_chart")
    assert len(charts) == 1
    raw = charts[0].proto.datasets[0].data.data
    return pa.ipc.open_stream(pa.BufferReader(raw)).read_all().to_pandas()
