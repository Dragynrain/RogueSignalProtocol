#!/usr/bin/env python3
"""
Integration tests for rendering systems.
Tests both graphics and glyph rendering modes with real game objects.

GlyphsMapRenderer.render_map catches every exception so a bad frame does not
crash the game. The autouse fixture below turns those reports into failures,
and the tests check what was drawn rather than only that nothing raised.
"""

import random
import unittest
from unittest.mock import Mock

import pytest
import tcod

from rsp.core.config import GameConfig, GameSettings
from rsp.core.engine import GameEngine
from rsp.entities.base import EnemyState, Position
from rsp.rendering.core import GameRenderer
from rsp.rendering.glyphs import GlyphsMapRenderer
from rsp.rendering.graphics import GraphicsMapRenderer
from rsp.utils.unicode import GameGlyphs
from tests.fixtures.simple_fixtures import create_test_map, player

TILE = 32


@pytest.fixture(autouse=True)
def errors_fail_the_test(monkeypatch):
    """Turn the renderers' non-fatal error reports into test failures."""
    from rsp.core.errors import GameErrorHandler

    def fail(error, context, user_message=None, fatal=False):
        raise AssertionError(f"render error in {context}: {error!r}") from error

    monkeypatch.setattr(GameErrorHandler, "handle_error", staticmethod(fail))


def _tile_config():
    """The glow and overlay sections of the real graphics_tiles.json."""
    import json

    with open("graphics_tiles.json", encoding="utf-8") as f:
        data = json.load(f)
    return {"glow": data["glow"], "overlays": data["overlays"], "moods": data["moods"]}


def _mock_tile_manager():
    tile_manager = Mock()
    tile_manager.get_sprite_texture = Mock(return_value=Mock())
    tile_manager.tile_width = TILE
    tile_manager.tile_height = TILE
    tile_manager.glow_margin = Mock(return_value=8)
    tile_manager.tile_mappings = _tile_config()
    tile_manager.mood = lambda name: _tile_config()["moods"][name]
    return tile_manager


def _mock_context():
    context = Mock()
    context.sdl_renderer = Mock()
    context.console_render = Mock()
    context.recommended_console_size = Mock(return_value=(1280, 800))
    context.sdl_window.size = (1280, 800)
    return context


def _engine(mode):
    """A seeded real engine with no enemies and the opening dialogue closed."""
    random.seed(42)
    settings = GameSettings()
    settings.graphics_mode = mode
    engine = GameEngine(sound_manager=Mock(), settings=settings)
    if engine.dialogue_state.is_active():
        engine.dialogue_state.close()
    engine.enemy_manager.enemies.clear()
    # An achievement popup left queued by an earlier test (same xdist worker)
    # would draw over the map and break the alpha checks
    from rsp.systems.achievements import AchievementManager

    AchievementManager.clear_pending_popups()
    return engine


def _console():
    return tcod.console.Console(GameConfig.SCREEN_WIDTH, GameConfig.SCREEN_HEIGHT)


def _row(console, y):
    return "".join(chr(c) for c in console.ch[y])


def _text(console):
    return "\n".join(_row(console, y) for y in range(console.height))


def _copy_dests(sdl_renderer):
    """Every dest rect passed to renderer.copy, with its angle (None if unrotated)."""
    out = []
    for call in sdl_renderer.copy.call_args_list:
        dest = call.kwargs.get("dest")
        if dest is not None:
            out.append((tuple(dest), call.kwargs.get("angle")))
    return out


class TestGraphicsRendererIntegration(unittest.TestCase):
    """Integration tests for GraphicsMapRenderer with real game objects."""

    def setUp(self):
        self.settings = GameSettings()
        self.settings.graphics_mode = "graphics"
        self.tile_manager = _mock_tile_manager()
        self.context = _mock_context()
        self.sdl_renderer = self.context.sdl_renderer
        self.renderer = GraphicsMapRenderer(
            tile_manager=self.tile_manager, context=self.context, settings=self.settings
        )
        # None falls back to the default viewport dimensions (55x44)
        self.renderer._get_tile_dimensions = Mock(return_value=(None, None))
        self.renderer._get_sdl_window_dimensions = Mock(return_value=(None, None))
        self.engine = _engine("graphics")

    def _player_rect(self):
        camera = self.renderer._calculate_camera_offset(self.engine.player, self.engine)
        sx, sy = self.renderer._world_to_console(self.engine.player.x, self.engine.player.y, camera)
        return self.renderer._get_tile_rect(sx, sy)

    def test_should_use_graphics_returns_true_when_properly_configured(self):
        self.assertTrue(self.renderer._should_use_graphics())

    def test_should_use_graphics_returns_false_when_missing_components(self):
        renderer_no_tm = GraphicsMapRenderer(
            tile_manager=None, context=self.context, settings=self.settings
        )
        self.assertFalse(renderer_no_tm._should_use_graphics())

        renderer_no_ctx = GraphicsMapRenderer(
            tile_manager=self.tile_manager, context=None, settings=self.settings
        )
        self.assertFalse(renderer_no_ctx._should_use_graphics())

        mock_context_no_sdl = Mock()
        mock_context_no_sdl.sdl_renderer = None
        renderer_no_sdl = GraphicsMapRenderer(
            tile_manager=self.tile_manager, context=mock_context_no_sdl, settings=self.settings
        )
        self.assertFalse(renderer_no_sdl._should_use_graphics())

    def test_world_to_console_coordinate_conversion(self):
        """Shared base-class conversion; row 0 is the status bar."""
        self.assertEqual(self.renderer._world_to_console(5, 5, Position(0, 0)), (5, 6))
        self.assertEqual(self.renderer._world_to_console(15, 15, Position(10, 10)), (5, 6))

    def test_is_in_viewport_boundary_checks(self):
        camera_offset = Position(0, 0)
        self.assertTrue(self.renderer._is_in_viewport(10, 10, camera_offset))
        self.assertFalse(self.renderer._is_in_viewport(-1, -1, camera_offset))
        self.assertFalse(self.renderer._is_in_viewport(1000, 1000, camera_offset))

    def test_grid_to_pixel_conversion(self):
        self.assertEqual(self.renderer._grid_to_pixel(5, 5), (5 * TILE, 5 * TILE))

    def test_get_tile_rect_returns_correct_bounds(self):
        self.assertEqual(self.renderer._get_tile_rect(5, 3), (5 * TILE, 3 * TILE, TILE, TILE))

    def test_render_sprites_layer_draws_player_sprite_at_player_tile(self):
        self.renderer.render_sprites_layer(self.engine)

        dests = [dest for dest, _ in _copy_dests(self.sdl_renderer)]
        self.assertIn(self._player_rect(), dests)

    def test_render_sprites_layer_draws_visible_enemy_at_its_tile(self):
        enemy = self.engine.enemy_manager.spawn_enemy(Position(8, 4), "scanner")
        self.assertTrue(self.engine.player.can_see_enemy(enemy, self.engine.game_map))

        self.renderer.render_sprites_layer(self.engine)

        camera = self.renderer._calculate_camera_offset(self.engine.player, self.engine)
        rect = self.renderer._get_tile_rect(*self.renderer._world_to_console(8, 4, camera))
        self.assertIn(rect, [dest for dest, _ in _copy_dests(self.sdl_renderer)])

    def test_render_overlay_layer_draws_rotated_movement_arrows(self):
        """One rotated arrow per predicted step, pointing the way the enemy moves."""
        enemy = self.engine.enemy_manager.spawn_enemy(Position(8, 3), "scanner")
        enemy.state = EnemyState.HOSTILE
        path = [Position(8, 4), Position(9, 5), Position(9, 6)]
        self.engine.get_enemy_next_positions = lambda e, n: path if e is enemy else []

        self.renderer.render_overlay_layer(self.engine)

        angles = [angle for _, angle in _copy_dests(self.sdl_renderer) if angle is not None]
        self.assertEqual(angles, [90.0, 45.0, 90.0])

    def test_get_pulse_intensity_returns_valid_range(self):
        intensity = self.renderer._get_pulse_intensity()
        self.assertGreaterEqual(intensity, 0.0)
        self.assertLessEqual(intensity, 1.0)


class TestGlyphsRendererIntegration(unittest.TestCase):
    """Integration tests for GlyphsMapRenderer with real game objects."""

    def setUp(self):
        self.settings = GameSettings()
        self.settings.graphics_mode = "glyph"
        self.renderer = GlyphsMapRenderer(settings=self.settings)
        self.console = _console()
        self.engine = _engine("glyph")

    def test_should_use_graphics_returns_false_in_glyph_mode(self):
        self.assertFalse(self.renderer._should_use_graphics())

    def test_calculate_camera_offset_centers_on_player(self):
        """Glyph viewport is 55x44 on a 50x50 map: x centres the map, y follows the player."""
        self.assertEqual(GameConfig.VIEWPORT_WIDTH("glyph"), 55)
        self.assertEqual(GameConfig.VIEWPORT_HEIGHT("glyph"), 44)
        cases = {(25, 10): (-3, 0), (25, 25): (-3, 3), (25, 30): (-3, 6), (25, 49): (-3, 6)}
        for (px, py), expected in cases.items():
            offset = self.renderer._calculate_camera_offset(player(x=px, y=py))
            self.assertEqual((offset.x, offset.y), expected, f"player at {(px, py)}")

    def test_render_map_draws_player_and_terrain(self):
        self.renderer.render_map(self.console, self.engine)

        camera = self.renderer._calculate_camera_offset(self.engine.player, self.engine)
        px, py = self.renderer._world_to_console(self.engine.player.x, self.engine.player.y, camera)
        self.assertEqual(chr(self.console.ch[py, px]), GameGlyphs.PLAYER)
        wx, wy = self.renderer._world_to_console(1, 1, camera)
        self.assertEqual(
            chr(self.console.ch[wy, wx]),
            self.renderer._get_smart_wall_character(self.engine.game_map, 1, 1),
        )

    def test_get_smart_wall_character_returns_box_drawing_char(self):
        test_map = create_test_map(20, 20)
        for x in range(5, 10):
            test_map.walls.add((x, 5))

        char = self.renderer._get_smart_wall_character(test_map, 7, 5)

        valid_chars = {"║", "═", "╔", "╗", "╚", "╝", "╠", "╣", "╦", "╩", "╬", "■"}
        self.assertIn(char, valid_chars)

    def _assert_rgb(self, color):
        self.assertEqual(len(color), 3)
        for component in color:
            self.assertIsInstance(component, int)
            self.assertGreaterEqual(component, 0)
            self.assertLessEqual(component, 255)

    def test_get_upgrade_color_returns_rgb_tuple(self):
        self._assert_rgb(self.renderer._get_upgrade_color("blue"))

    def test_get_story_fragment_color_returns_rgb_tuple(self):
        self._assert_rgb(self.renderer._get_story_fragment_color(100))

    def test_get_player_color_returns_rgb_tuple(self):
        self._assert_rgb(self.renderer._get_player_color(player(10, 10)))

    def test_safely_overlay_tile_sets_background_and_ignores_blank_cells(self):
        self.console.print(5, 5, "x")
        self.renderer._safely_overlay_tile(self.console, 5, 5, (255, 0, 0))
        self.assertEqual(tuple(self.console.bg[5, 5]), (255, 0, 0))
        self.assertEqual(chr(self.console.ch[5, 5]), "x")

        # Fog of war (blank cell) keeps its background
        before = tuple(self.console.bg[6, 6])
        self.renderer._safely_overlay_tile(self.console, 6, 6, (255, 0, 0))
        self.assertEqual(tuple(self.console.bg[6, 6]), before)

        # Out of bounds is ignored
        self.renderer._safely_overlay_tile(self.console, 500, 500, (255, 0, 0))


class TestGameRendererIntegration(unittest.TestCase):
    """Integration tests for GameRenderer orchestration."""

    def setUp(self):
        self.tile_manager = _mock_tile_manager()
        self.context = _mock_context()
        self.sdl_renderer = self.context.sdl_renderer
        self.console = _console()

    def _graphics_renderer(self, engine):
        renderer = GameRenderer(
            settings=engine.settings, tile_manager=self.tile_manager, context=self.context
        )
        renderer.graphics_renderer._get_tile_dimensions = Mock(return_value=(None, None))
        renderer.graphics_renderer._get_sdl_window_dimensions = Mock(return_value=(None, None))
        return renderer

    def test_game_renderer_has_graphics_renderer_in_graphics_mode(self):
        engine = _engine("graphics")
        renderer = self._graphics_renderer(engine)
        self.assertTrue(renderer._is_graphics_mode_available())
        self.assertIsNotNone(renderer.graphics_renderer)

    def test_render_game_in_glyph_mode_draws_map_and_status_bar(self):
        engine = _engine("glyph")
        renderer = GameRenderer(settings=engine.settings)

        renderer.render_game(self.console, engine)

        self.assertIn("CPU:", _row(self.console, 0))
        self.assertIn(GameGlyphs.PLAYER, _text(self.console))
        self.sdl_renderer.present.assert_not_called()

    def test_graphics_main_screen_alpha_mask(self):
        """Viewport transparent so sprites show; status bar, panel and log opaque."""
        engine = _engine("graphics")
        renderer = self._graphics_renderer(engine)

        renderer.render_game(self.console, engine, context=self.context)

        alpha = self.console.rgba["bg"][:, :, 3]
        panel_y = GameConfig.PANEL_Y()
        log_x = GameConfig.GAME_AREA_WIDTH()
        self.assertTrue((alpha[1:panel_y, :log_x] == 0).all(), "map viewport must be see-through")
        self.assertTrue((alpha[0, :] == 255).all(), "status bar row")
        self.assertTrue((alpha[panel_y:, :] == 255).all(), "bottom panel")
        self.assertTrue((alpha[:panel_y, log_x:] == 255).all(), "info panel and log")
        self.context.console_render.render.assert_called_once_with(self.console)
        self.sdl_renderer.present.assert_called_once()

    def test_graphics_main_screen_draws_sprites_under_the_console(self):
        engine = _engine("graphics")
        renderer = self._graphics_renderer(engine)
        console_texture = self.context.console_render.render.return_value

        renderer.render_game(self.console, engine, context=self.context)

        copies = [call.args[0] for call in self.sdl_renderer.copy.call_args_list if call.args]
        self.assertIn(console_texture, copies)
        dest_calls = [c for c in self.sdl_renderer.copy.call_args_list if "dest" in c.kwargs]
        self.assertTrue(dest_calls, "sprites were drawn")
        first_console = self.sdl_renderer.copy.call_args_list.index(
            next(c for c in self.sdl_renderer.copy.call_args_list if c.args == (console_texture,))
        )
        first_sprite = self.sdl_renderer.copy.call_args_list.index(dest_calls[0])
        self.assertLess(first_sprite, first_console, "sprites go under the console")

    def test_switching_modes_on_the_same_engine(self):
        """glyph -> graphics -> glyph: each frame uses that mode's pipeline."""
        engine = _engine("glyph")
        renderer = self._graphics_renderer(engine)

        renderer.render_game(self.console, engine, context=self.context)
        self.assertIn(GameGlyphs.PLAYER, _text(self.console))
        self.sdl_renderer.present.assert_not_called()

        engine.settings.graphics_mode = "graphics"
        renderer.render_game(self.console, engine, context=self.context)
        self.assertNotIn(GameGlyphs.PLAYER, _text(self.console), "sprites replace glyphs")
        self.assertEqual(self.console.rgba["bg"][10, 10, 3], 0)
        self.sdl_renderer.present.assert_called_once()

        engine.settings.graphics_mode = "glyph"
        renderer.render_game(self.console, engine, context=self.context)
        self.assertIn(GameGlyphs.PLAYER, _text(self.console))
        self.assertTrue((self.console.rgba["bg"][:, :, 3] == 255).all(), "glyph frame is opaque")
        self.sdl_renderer.present.assert_called_once()

    def test_graphics_overlay_screen_is_opaque_and_presented(self):
        """Inventory in graphics mode covers the map: no transparency, one present."""
        engine = _engine("graphics")
        engine.show_inventory = True
        renderer = self._graphics_renderer(engine)

        renderer.render_game(self.console, engine, context=self.context)

        self.assertIn("INVENTORY SYSTEM", _text(self.console))
        self.assertTrue((self.console.rgba["bg"][:, :, 3] == 255).all())
        console_texture = self.context.console_render.render.return_value
        self.sdl_renderer.copy.assert_called_with(console_texture)
        self.sdl_renderer.present.assert_called_once()

    def test_graphics_help_draws_its_sprites(self):
        engine = _engine("graphics")
        engine.show_help = True
        renderer = self._graphics_renderer(engine)

        renderer.render_game(self.console, engine, context=self.context)

        self.assertIn("MAP SYMBOLS", _text(self.console))
        sprite_copies = [c for c in self.sdl_renderer.copy.call_args_list if "dest" in c.kwargs]
        self.assertTrue(sprite_copies, "help page sprites were drawn")
        self.sdl_renderer.present.assert_called_once()

    def test_dialogue_drawn_over_main_screen_and_overlays(self):
        engine = _engine("glyph")
        from rsp.ui.dialogue import create_gateway_dialogue

        dialogue = create_gateway_dialogue()
        engine.dialogue_state.show(dialogue)
        renderer = GameRenderer(settings=engine.settings)

        renderer.render_game(self.console, engine)
        self.assertIn(dialogue.title, _text(self.console))

        engine.show_inventory = True
        console = _console()
        renderer.render_game(console, engine)
        self.assertIn(dialogue.title, _text(console))

    def test_render_game_with_inventory_screen(self):
        engine = _engine("glyph")
        engine.show_inventory = True
        GameRenderer(settings=engine.settings).render_game(self.console, engine)
        self.assertIn("INVENTORY SYSTEM", _text(self.console))

    def test_render_game_with_help_screen(self):
        engine = _engine("glyph")
        engine.show_help = True
        GameRenderer(settings=engine.settings).render_game(self.console, engine)
        self.assertIn("HELP (Page 1/", _text(self.console))

    def _render_lore(self, mode, discovered):
        # Fragment progress persists in the shared data dir, so set it explicitly
        engine = _engine("glyph")
        engine.show_lore_viewer = True
        engine.lore_viewer_mode = mode
        engine.lore_viewer_selection = 0
        renderer = GameRenderer(settings=engine.settings)
        lore_menu = renderer._get_or_create_lore_menu()
        lore_menu._load_story_fragments()
        lore_menu.story_fragment_manager.discovered_fragments = list(discovered)
        renderer.render_game(self.console, engine)
        return _text(self.console)

    def test_render_game_with_lore_viewer_list(self):
        self.assertIn("RECOVERED DATA FRAGMENTS", self._render_lore("list", []))

    def test_render_game_with_lore_viewer_reading(self):
        self.assertIn("DATA FRAGMENT #1", self._render_lore("reading", [0]))


class TestRenderingErrorConditions(unittest.TestCase):
    """Edge cases that must render without a reported error."""

    def test_render_with_no_enemies(self):
        engine = _engine("glyph")
        console = _console()
        GameRenderer(settings=engine.settings).render_game(console, engine)
        self.assertIn(GameGlyphs.PLAYER, _text(console))

    def test_render_with_player_out_of_bounds(self):
        """An off-map player is skipped (logged), not drawn and not an error."""
        engine = _engine("glyph")
        engine.player.x = -1000
        engine.player.y = -1000
        console = _console()

        GlyphsMapRenderer(settings=engine.settings).render_map(console, engine)

        self.assertNotIn(GameGlyphs.PLAYER, _text(console))
