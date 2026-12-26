"""
Aiming shows what firing would do: the cursor is white when the shot works,
gray when it would fail, red when the blast would hit you. Zones skip walls the
player knows about, and arrows step aside for pickups.
"""

from unittest.mock import Mock

import pytest

from rsp.core.config import GameSettings
from rsp.core.data import GameData
from rsp.entities.base import Colors, Position
from rsp.utils import targeting
from tests.unit.test_graphics_overlays import _renderer


@pytest.fixture
def game():
    from rsp.core.engine import GameEngine

    engine = GameEngine(sound_manager=Mock(), settings=GameSettings())
    if engine.dialogue_state.is_active():
        engine.dialogue_state.close()
    engine.enemy_manager.enemies.clear()
    return engine


def _floor_at_distance(game, d):
    p = game.player.position
    for dx in range(-d, d + 1):
        for dy in range(-d, d + 1):
            pos = Position(p.x + dx, p.y + dy)
            if max(abs(dx), abs(dy)) == d and game.game_map.is_valid_position(pos):
                if not game.game_map.is_wall(pos):
                    return pos
    raise AssertionError("no floor")


def _aim(game, key, pos):
    game.targeting_mode, game.targeting_exploit, game.cursor_position = True, key, pos


class TestCursorState:
    def test_out_of_range_has_no_effect(self, game):
        exploit = GameData.EXPLOITS["code_injection"]
        _aim(game, "code_injection", _floor_at_distance(game, exploit.range + 1))
        assert targeting.cursor_state(game) == targeting.NO_EFFECT

    def test_single_target_needs_a_seen_enemy(self, game):
        pos = _floor_at_distance(game, 2)
        _aim(game, "code_injection", pos)
        assert targeting.cursor_state(game) == targeting.NO_EFFECT
        enemy = game.enemy_manager.spawn_enemy(pos, "hunter")
        game.player.can_see_enemy = Mock(return_value=True)
        assert targeting.cursor_state(game) == targeting.VALID
        # A hidden enemy is not given away
        game.player.can_see_enemy = Mock(return_value=False)
        game.game_state.threat_scan_turns = 0
        assert enemy in game.enemies
        assert targeting.cursor_state(game) == targeting.NO_EFFECT

    def test_blast_that_reaches_you_is_danger(self, game):
        bomb = GameData.EXPLOITS["logic_bomb"]
        _aim(game, "logic_bomb", _floor_at_distance(game, bomb.effect_radius))
        assert targeting.cursor_state(game) == targeting.DANGER
        _aim(game, "logic_bomb", _floor_at_distance(game, bomb.effect_radius + 1))
        assert targeting.cursor_state(game) == targeting.VALID

    def test_graphics_cursor_colours(self, game):
        r, *_ = _renderer()
        tints = []
        texture = Mock()
        type(texture).color_mod = property(lambda s: None, lambda s, v: tints.append(v))
        r.tile_manager.get_tile = lambda name, fail_silently=False: texture
        r._is_in_viewport = Mock(return_value=True)
        bomb = GameData.EXPLOITS["logic_bomb"]
        _aim(game, "logic_bomb", _floor_at_distance(game, bomb.effect_radius))
        r._render_targeting_cursor(game, Position(0, 0))
        assert tints[0] == Colors.RED


class TestZones:
    def test_known_walls_are_left_out_unknown_tiles_are_not(self, game):
        r, *_ = _renderer()
        game_map = game.game_map
        bomb = GameData.EXPLOITS["logic_bomb"]
        _aim(game, "logic_bomb", game.player.position)
        zones = []
        r._draw_zone = Mock(side_effect=lambda tiles, *a: zones.append(set(tiles)))
        known_wall = unknown_wall = None
        for x in range(game_map.width):
            for y in range(game_map.height):
                if game_map.is_wall(Position(x, y)):
                    p = game.player.position
                    if max(abs(x - p.x), abs(y - p.y)) <= bomb.range:
                        if known_wall is None:
                            known_wall = (x, y)
                        elif unknown_wall is None:
                            unknown_wall = (x, y)
        assert known_wall and unknown_wall, "test map needs two walls in range"
        game_map.explored_tiles.add(known_wall)
        game_map.explored_tiles.discard(unknown_wall)
        game.visible_tiles.discard(unknown_wall)
        r._render_targeting_zones(game, Position(0, 0))
        reach = zones[0]
        assert known_wall not in reach
        assert unknown_wall in reach  # leaving it out would show it is a wall


class TestArrowsOverPickups:
    def test_arrow_on_a_pickup_shrinks_into_the_corner(self, game):
        r, ctx, *_ = _renderer()
        enemy = game.enemy_manager.spawn_enemy(_floor_at_distance(game, 3), "patrol")
        game.player.can_see_enemy = Mock(return_value=True)
        step = _floor_at_distance(game, 2)
        game.get_enemy_next_positions = Mock(return_value=[step])
        game.game_map.explored_tiles.add((step.x, step.y))
        r._is_in_viewport = Mock(return_value=True)
        r._draw_path_dots = Mock()

        def arrow_dest():
            ctx.sdl_renderer.copy.reset_mock()
            r._render_movement_prediction(game, Position(0, 0), 8)
            return ctx.sdl_renderer.copy.call_args.kwargs["dest"]

        plain = arrow_dest()
        key = next(iter(game.game_map.code_hacks))
        game.game_map.code_hacks[(step.x, step.y)] = game.game_map.code_hacks.pop(key)
        on_pickup = arrow_dest()
        assert on_pickup[2] < plain[2]  # smaller
        tile = r._get_tile_rect(*r._world_to_console(step.x, step.y, Position(0, 0)))
        assert on_pickup[:2] == tile[:2]  # in the top left corner
        assert enemy in game.enemies
