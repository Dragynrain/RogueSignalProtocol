"""
Enemy movement-prediction arrows must point the same way in both modes.

Glyph mode draws Position.arrow_char_to (a Unicode arrow); graphics mode rotates
the arrow sprite by Position.angle_to (degrees clockwise from east, y down).
"""

import pytest

from rsp.entities.base import Position

# Sprite rotation that matches each glyph arrow (screen y grows downwards)
ANGLE_FOR_ARROW = {
    "→": 0.0,
    "↘": 45.0,
    "↓": 90.0,
    "↙": 135.0,
    "←": 180.0,
    "↖": 225.0,
    "↑": 270.0,
    "↗": 315.0,
}

DIRECTIONS = [
    ((1, 0), "→"),
    ((1, 1), "↘"),
    ((0, 1), "↓"),
    ((-1, 1), "↙"),
    ((-1, 0), "←"),
    ((-1, -1), "↖"),
    ((0, -1), "↑"),
    ((1, -1), "↗"),
]


@pytest.mark.parametrize("step,arrow", DIRECTIONS)
def test_glyph_arrow_for_each_direction(step, arrow):
    start = Position(10, 10)
    assert start.arrow_char_to(Position(10 + step[0], 10 + step[1])) == arrow


@pytest.mark.parametrize("step,arrow", DIRECTIONS)
def test_sprite_angle_matches_glyph_arrow(step, arrow):
    start = Position(10, 10)
    end = Position(10 + step[0], 10 + step[1])
    assert start.angle_to(end) == pytest.approx(ANGLE_FOR_ARROW[start.arrow_char_to(end)])


def test_longer_steps_use_the_same_eight_directions():
    start = Position(10, 10)
    assert start.arrow_char_to(Position(14, 11)) == "↘"
    assert start.arrow_char_to(Position(10, 3)) == "↑"


def test_same_position_and_none():
    pos = Position(3, 3)
    assert pos.arrow_char_to(pos) == "·"
    assert pos.arrow_char_to(None) == "→"
    assert pos.angle_to(pos) == 0.0
    assert pos.angle_to(None) == 0.0
