"""Geometry contract for the spiral demo.

Invariants (a small feature should keep these green): point count, the origin,
monotonic radius, and staying inside the unit disk.

Characterization (a feature that changes the formula should update these):
fractional turn width, the last point stopping short of radius 1, and
counterclockwise angles. The golden coordinates were taken from the original
inline loop.
"""

from __future__ import annotations

import math

import pandas as pd
import pytest

from spiral import (
    DEFAULT_POINTS,
    DEFAULT_TURNS,
    MAX_POINTS,
    points_per_turn,
    spiral_points,
)

GOLDEN_8_BY_2 = [
    (0.0, 0.0),
    (7.654042494670958e-18, 0.125),
    (-0.25, 3.061616997868383e-17),
    (-6.888638245203862e-17, -0.375),
    (0.5, 0.0),
    (-0.625, 7.654042494670958e-17),
    (0.75, -1.8369701987210297e-16),
    (-0.875, 3.214697847761802e-16),
]

# 5 / 2 == 2.5, so three samples fall in the first turn and two in the second.
GOLDEN_5_BY_2 = [
    (0.0, 0.0),
    (-0.16180339887498948, 0.11755705045849466),
    (0.1236067977499789, -0.3804226065180615),
    (-0.48541019662496837, 0.35267115137548394),
    (0.2472135954999582, 0.7608452130361228),
]


def test_points_per_turn_uses_true_division():
    assert points_per_turn(5, 2) == 2.5
    assert points_per_turn(DEFAULT_POINTS, DEFAULT_TURNS) == DEFAULT_POINTS / DEFAULT_TURNS


def test_point_count_matches_the_request():
    assert len(spiral_points(1, 1)) == 1
    assert len(spiral_points(DEFAULT_POINTS, DEFAULT_TURNS)) == DEFAULT_POINTS
    assert len(spiral_points(MAX_POINTS, 1)) == MAX_POINTS


def test_first_point_is_the_origin():
    for total_points, num_turns in ((1, 1), (1, 100), (8, 2), (5, 2)):
        assert spiral_points(total_points, num_turns)[0] == (0.0, 0.0)


def test_radius_grows_as_index_over_total_points():
    total_points, num_turns = 8, 2
    for index, point in enumerate(spiral_points(total_points, num_turns)):
        radius = math.hypot(point.x, point.y)
        assert radius == pytest.approx(index / total_points)


def test_last_point_stops_short_of_the_unit_circle():
    total_points = 8
    last = spiral_points(total_points, 2)[-1]
    assert math.hypot(last.x, last.y) == pytest.approx((total_points - 1) / total_points)
    assert math.hypot(last.x, last.y) < 1


def test_points_stay_inside_the_unit_disk():
    for point in spiral_points(64, 5):
        assert math.hypot(point.x, point.y) <= 1


def test_radius_is_strictly_increasing():
    radii = [math.hypot(point.x, point.y) for point in spiral_points(30, 4)]
    assert radii == sorted(radii)
    assert len(set(radii)) == len(radii)


def test_spiral_is_deterministic():
    assert spiral_points(20, 3) == spiral_points(20, 3)


def test_default_spiral_is_counterclockwise():
    """The second sample of an even two-turn spiral sits on the positive y-axis."""
    point = spiral_points(8, 2)[1]
    assert point.x == pytest.approx(0.0, abs=1e-12)
    assert point.y > 0


def test_fractional_turn_width_golden_spiral():
    _assert_golden(spiral_points(5, 2), GOLDEN_5_BY_2)


def test_even_turn_width_golden_spiral():
    _assert_golden(spiral_points(8, 2), GOLDEN_8_BY_2)


def test_more_turns_than_points_stays_at_the_origin():
    assert spiral_points(1, 100) == [(0.0, 0.0)]


@pytest.mark.parametrize(
    ("total_points", "num_turns", "match"),
    [
        (0, 1, "total_points must be an integer >= 1"),
        (-3, 1, "total_points must be an integer >= 1"),
        (True, 1, "total_points must be an integer >= 1"),
        (1.2, 1, "total_points must be an integer >= 1"),
        ("8", 2, "total_points must be an integer >= 1"),
        (4, 0, "num_turns must be an integer >= 1"),
        (4, -1, "num_turns must be an integer >= 1"),
        (4, False, "num_turns must be an integer >= 1"),
        (4, 1.5, "num_turns must be an integer >= 1"),
    ],
)
def test_invalid_counts_raise(total_points, num_turns, match):
    with pytest.raises(ValueError, match=match):
        spiral_points(total_points, num_turns)
    with pytest.raises(ValueError, match=match):
        points_per_turn(total_points, num_turns)


def test_points_are_xy_records_for_the_chart():
    frame = pd.DataFrame(spiral_points(4, 2))
    assert list(frame.columns) == ["x", "y"]
    assert len(frame) == 4
    assert frame.iloc[0].tolist() == [0.0, 0.0]


def _assert_golden(points, expected):
    assert len(points) == len(expected)
    for point, (x, y) in zip(points, expected, strict=True):
        assert point.x == pytest.approx(x)
        assert point.y == pytest.approx(y)
