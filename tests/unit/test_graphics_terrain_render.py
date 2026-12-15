"""
Unit tests for GraphicsMapRenderer._terrain_texture: which terrain texture a
map position gets in graphics mode (wall joins, floor variants, blind spots).
"""

from unittest.mock import Mock

import pytest

from rsp.core.config import GameConfig
from rsp.entities.base import Position
from rsp.rendering.graphics import GraphicsMapRenderer


def _game(walls=(), blind=()):
    game = Mock()
    game.game_map.is_wall = lambda p: (p.x, p.y) in walls
    game.game_map.is_blind_spot = lambda p: (p.x, p.y) in blind
    game.game_state.level = 0
    return game


@pytest.fixture
def renderer():
    tm = Mock()
    tm.get_wall_tile = Mock(side_effect=lambda key, edge_color=None: ("wall", key))
    tm.mood = Mock(return_value={"terrain_tint": [255, 255, 255], "edge_color": [1, 2, 3]})
    tm.get_floor_tile = Mock(side_effect=lambda x, y: ("floor", x, y))
    tm.get_tile = Mock(side_effect=lambda name: (name,))
    tm.get_blind_tile = Mock(side_effect=lambda key: ("blind", key))
    return GraphicsMapRenderer(tile_manager=tm, context=Mock(), settings=Mock())


def test_wall_gets_join_from_neighbours(renderer):
    # Wall at (5, 5) with walls left and right, floor above and below.
    game = _game(walls={(4, 5), (5, 5), (6, 5)})
    assert renderer._terrain_texture(game, Position(5, 5)) == ("wall", (True, True, False, False))


def test_map_edge_counts_as_wall(renderer):
    game = _game(walls={(0, 0), (1, 0), (0, 1)})
    # Above and left of (0, 0) are off the map: solid, not floor.
    floor_below, floor_above, floor_left, floor_right = renderer._terrain_texture(
        game, Position(0, 0)
    )[1]
    assert (floor_above, floor_left) == (False, False)
    assert floor_below is False and floor_right is False


def test_floor_uses_position_variant(renderer):
    assert renderer._terrain_texture(_game(), Position(3, 4)) == ("floor", 3, 4)


def test_blind_spot_joins_to_floor_neighbours(renderer):
    # Blind spot at (2, 2) with another below and a wall to the left: open above and right.
    game = _game(blind={(2, 2), (2, 3)}, walls={(1, 2)})
    assert renderer._terrain_texture(game, Position(2, 2)) == ("blind", (False, True, False, True))


def test_hidden_blind_spot_draws_as_floor(renderer):
    game = _game(blind={(2, 2)})
    assert renderer._terrain_texture(game, Position(2, 2), hide_blind_spot=True) == ("floor", 2, 2)


def test_last_map_row_wall_has_solid_below(renderer):
    y = GameConfig.MAP_HEIGHT - 1
    game = _game(walls={(3, y)})
    assert renderer._terrain_texture(game, Position(3, y))[1][0] is False
