"""
Glyph-mode map rendering on a real offscreen console.

GlyphsMapRenderer.render_map catches every exception so a bad frame never
crashes the game. These tests patch GameErrorHandler.handle_error to raise, so
a broken layer fails the test instead of being swallowed, and they check what
was actually drawn (characters and colours), not just that nothing crashed.
"""

import random
from unittest.mock import Mock

import pytest
import tcod

from rsp.core.config import GameConfig, GameSettings
from rsp.core.data import GameData
from rsp.entities.base import Colors, EnemyState, Position
from rsp.rendering.glyphs import GlyphsMapRenderer
from rsp.utils.colors import ColorManager
from rsp.utils.unicode import GameGlyphs


@pytest.fixture(autouse=True)
def errors_fail_the_test(monkeypatch):
    """Turn the renderer's non-fatal error reports into test failures."""
    from rsp.core.errors import GameErrorHandler

    def fail(error, context, user_message=None, fatal=False):
        raise AssertionError(f"render error in {context}: {error!r}") from error

    monkeypatch.setattr(GameErrorHandler, "handle_error", staticmethod(fail))


@pytest.fixture
def game():
    """A real engine on level 1 with no enemies and the player in the spawn room."""
    from rsp.core.engine import GameEngine

    random.seed(42)  # the level seed comes from the global RNG
    settings = GameSettings()
    settings.graphics_mode = "glyph"
    engine = GameEngine(sound_manager=Mock(), settings=settings)
    if engine.dialogue_state.is_active():
        engine.dialogue_state.close()
    engine.enemy_manager.enemies.clear()
    assert (engine.player.x, engine.player.y) == (6, 6)
    return engine


@pytest.fixture
def renderer():
    return GlyphsMapRenderer(settings=GameSettings())


def _render(renderer, game):
    console = tcod.console.Console(GameConfig.SCREEN_WIDTH, GameConfig.SCREEN_HEIGHT)
    renderer.render_map(console, game)
    return console


def _cell(renderer, game, console, x, y):
    """(char, fg) drawn for world tile (x, y)."""
    camera = renderer._calculate_camera_offset(game.player, game)
    cx, cy = renderer._world_to_console(x, y, camera)
    return chr(console.ch[cy, cx]), tuple(int(c) for c in console.fg[cy, cx])


def _far_floor(game, renderer):
    """A floor tile in the viewport that is well beyond the player's sight."""
    camera = renderer._calculate_camera_offset(game.player, game)
    reach = game.player.get_vision_range() + 2
    return next(
        (x, y)
        for y in range(GameConfig.MAP_HEIGHT)
        for x in range(GameConfig.MAP_WIDTH)
        if (x, y) not in game.game_map.walls
        and max(abs(x - game.player.x), abs(y - game.player.y)) > reach
        and renderer._is_in_viewport(x, y, camera)
    )


def _spawn(game, x, y, enemy_type="scanner", state=None):
    enemy = game.enemy_manager.spawn_enemy(Position(x, y), enemy_type)
    if state is not None:
        enemy.state = state
    return enemy


class TestTerrainAndPlayer:
    def test_player_glyph_at_player_tile(self, renderer, game):
        console = _render(renderer, game)
        char, _ = _cell(renderer, game, console, 6, 6)
        assert char == GameGlyphs.PLAYER

    def test_visible_floor_and_walls_are_drawn(self, renderer, game):
        """The spawn room interior is floor and its border uses wall glyphs."""
        console = _render(renderer, game)
        floor_char, _ = _cell(renderer, game, console, 4, 4)
        wall_char, _ = _cell(renderer, game, console, 1, 1)
        assert (1, 1) in game.game_map.walls
        assert wall_char == renderer._get_smart_wall_character(game.game_map, 1, 1)
        assert wall_char != floor_char
        assert floor_char != " "

    def test_unexplored_tiles_stay_blank(self, renderer, game):
        far = _far_floor(game, renderer)
        assert far not in game.game_map.explored_tiles
        console = _render(renderer, game)
        assert _cell(renderer, game, console, *far)[0] == " "


class TestEnemies:
    def test_visible_enemy_drawn_with_its_symbol_and_colour(self, renderer, game):
        enemy = _spawn(game, 8, 4)
        console = _render(renderer, game)
        char, fg = _cell(renderer, game, console, 8, 4)
        assert char == enemy.type_data.symbol
        assert fg == tuple(enemy.get_color())

    def test_enemy_out_of_sight_is_hidden(self, renderer, game):
        hidden = _far_floor(game, renderer)
        enemy = _spawn(game, *hidden)
        assert not game.player.can_see_enemy(enemy, game.game_map)
        console = _render(renderer, game)
        assert _cell(renderer, game, console, *hidden)[0] != enemy.type_data.symbol

    def test_threat_scan_reveals_hidden_enemy_in_cyan(self, renderer, game):
        hidden = _far_floor(game, renderer)
        enemy = _spawn(game, *hidden)
        assert not game.player.can_see_enemy(enemy, game.game_map)
        game.game_state.threat_scan_turns = 3
        console = _render(renderer, game)
        char, fg = _cell(renderer, game, console, *hidden)
        assert char == enemy.type_data.symbol
        assert fg == tuple(Colors.CYAN)

    def test_last_known_position_shows_dimmed_question_mark(self, renderer, game):
        enemy = _spawn(game, *_far_floor(game, renderer))
        assert not game.player.can_see_enemy(enemy, game.game_map)
        game.game_map.last_known_enemy_positions[enemy.id] = (Position(8, 4), game.turn)
        console = _render(renderer, game)
        char, fg = _cell(renderer, game, console, 8, 4)
        assert char == "?"
        assert fg == tuple(c // 3 for c in enemy.get_color())


class TestVisionOverlay:
    def _bg(self, renderer, game, console, x, y):
        camera = renderer._calculate_camera_offset(game.player, game)
        cx, cy = renderer._world_to_console(x, y, camera)
        return tuple(int(c) for c in console.bg[cy, cx])

    def test_hostile_enemy_tints_the_tiles_it_can_see(self, renderer, game):
        _spawn(game, 8, 4, state=EnemyState.HOSTILE)
        console = _render(renderer, game)
        # (4, 4) is open floor inside the spawn room, in the scanner's range
        assert (4, 4) not in game.game_map.blind_spots
        assert self._bg(renderer, game, console, 4, 4) == tuple(Colors.VISION_HOSTILE)

    def test_overlay_colour_follows_enemy_state(self, renderer, game):
        _spawn(game, 8, 4, state=EnemyState.UNAWARE)
        console = _render(renderer, game)
        assert self._bg(renderer, game, console, 4, 4) == tuple(Colors.VISION_UNAWARE)

    def test_no_overlay_without_a_visible_enemy(self, renderer, game):
        console = _render(renderer, game)
        assert self._bg(renderer, game, console, 4, 4) not in {
            tuple(Colors.VISION_HOSTILE),
            tuple(Colors.VISION_ALERT),
            tuple(Colors.VISION_UNAWARE),
        }


class TestMovementPrediction:
    def test_arrows_follow_the_planned_path(self, renderer, game):
        enemy = _spawn(game, 8, 3, state=EnemyState.HOSTILE)
        path = [Position(8, 4), Position(9, 5), Position(9, 6)]
        game.get_enemy_next_positions = lambda e, n: path if e is enemy else []

        console = _render(renderer, game)

        arrows = [_cell(renderer, game, console, p.x, p.y)[0] for p in path]
        assert arrows == ["↓", "↘", "↓"]

    def test_arrows_dim_with_each_step(self, renderer, game):
        enemy = _spawn(game, 8, 3, state=EnemyState.HOSTILE)
        path = [Position(8, 4), Position(8, 5), Position(8, 6)]
        game.get_enemy_next_positions = lambda e, n: path if e is enemy else []

        console = _render(renderer, game)

        brightness = [sum(_cell(renderer, game, console, p.x, p.y)[1]) for p in path]
        assert brightness[0] > brightness[1] > brightness[2]

    def test_no_arrow_drawn_over_the_player(self, renderer, game):
        enemy = _spawn(game, 8, 4, state=EnemyState.HOSTILE)
        path = [Position(7, 5), Position(6, 6)]
        game.get_enemy_next_positions = lambda e, n: path if e is enemy else []

        console = _render(renderer, game)

        assert _cell(renderer, game, console, 7, 5)[0] == "↙"
        assert _cell(renderer, game, console, 6, 6)[0] == GameGlyphs.PLAYER


class TestAutowalkAndTargeting:
    def test_autowalk_path_dots_and_destination_marker(self, renderer, game):
        game.autowalk.active = True
        game.autowalk.path = [Position(7, 7), Position(8, 8), Position(9, 8)]
        game.autowalk.current_step = 0

        console = _render(renderer, game)

        assert _cell(renderer, game, console, 7, 7) == (
            "·",
            tuple(ColorManager.get("path_colors", "path_cyan")),
        )
        assert _cell(renderer, game, console, 9, 8)[0] == GameGlyphs.TARGETING

    def test_targeting_cursor_drawn_in_its_aiming_state_colour(self, renderer, game):
        """Same rule as graphics mode (utils/targeting.py)."""
        from rsp.utils.targeting import cursor_color, cursor_state

        exploit_key = next(iter(GameData.EXPLOITS))
        game.targeting_mode = True
        game.targeting_exploit = exploit_key
        game.cursor_position = Position(8, 7)

        console = _render(renderer, game)

        expected = tuple(cursor_color(cursor_state(game)))
        assert _cell(renderer, game, console, 8, 7) == (GameGlyphs.TARGETING, expected)

    def test_look_cursor_drawn_in_cyan(self, renderer, game):
        game.look_mode = True
        game.look_cursor_position = Position(4, 8)

        console = _render(renderer, game)

        assert _cell(renderer, game, console, 4, 8) == (GameGlyphs.TARGETING, tuple(Colors.CYAN))
