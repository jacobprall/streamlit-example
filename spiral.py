"""Archimedean spiral drawn by the Streamlit demo.

The geometry is independent of Streamlit so the factory verify command can
exercise it with pytest. Slider bounds and the chart's mark live here too:
``streamlit_app.py`` only wires widgets to these names.
"""

from __future__ import annotations

import math
from collections import namedtuple

Point = namedtuple("Point", "x y")

MIN_POINTS = 1
MAX_POINTS = 5000
DEFAULT_POINTS = 2000

MIN_TURNS = 1
MAX_TURNS = 100
DEFAULT_TURNS = 9

POINT_COLOR = "#0068c9"
POINT_OPACITY = 0.5
CHART_HEIGHT = 500
CHART_WIDTH = 500


def points_per_turn(total_points: int, num_turns: int) -> float:
    """Return the fractional number of samples in one turn.

    The original demo uses true division, so a turn is ``total_points /
    num_turns`` samples wide even when that is not a whole number. Indexes
    land in turn ``floor(index / spacing)``.
    """
    _require_positive_int("total_points", total_points)
    _require_positive_int("num_turns", num_turns)
    return total_points / num_turns


def spiral_points(total_points: int, num_turns: int) -> list[Point]:
    """Return ``total_points`` samples on the demo spiral.

    Radius is ``index / total_points``, so the first point is the origin and
    the last point stays inside the unit circle. The angle starts on the
    positive x-axis and increases counterclockwise. One full turn is
    ``points_per_turn`` samples wide.
    """
    spacing = points_per_turn(total_points, num_turns)
    points: list[Point] = []
    for index in range(total_points):
        curr_turn, offset = divmod(index, spacing)
        angle = (curr_turn + 1) * 2 * math.pi * offset / spacing
        radius = index / total_points
        points.append(Point(radius * math.cos(angle), radius * math.sin(angle)))
    return points


def _require_positive_int(name: str, value: object) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be an integer >= 1")
