#!/usr/bin/env python3
"""
New Game Smoke Tests - End-to-End validation of game startup.

These tests simulate the exact flow that happens when a player clicks "New Game"
to catch integration issues that unit tests miss. Tests both rendering modes
and level generation strategies.

Critical: These tests use actual GameEngine initialization with minimal mocking
to validate real-world game startup scenarios.
"""

import os
import sys

import pytest
import tcod

# Add the project root directory to sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from rsp.core.config import GameConfig, GameSettings
from rsp.core.engine import GameEngine
from rsp.entities.base import Position
from rsp.level.generator import LevelGenerator
from rsp.level.map import GameMap
from rsp.level.structure import BSPRoomGenerator, RoomGenerator
from rsp.rendering.core import GameRenderer
from rsp.utils.unicode import GameGlyphs


class TestNewGameSmokeTests:
    """Smoke tests for New Game flow - catches critical startup bugs."""

    def test_new_game_default_configuration(self):
        """
        Test New Game with default configuration (what players actually use).

        This test catches bugs that only appear in the real game startup flow,
        like the BSP bugs that weren't caught by unit tests.
        """
        # Create game engine with default settings (BSP enabled)
        # NOTE: Level generation happens automatically in __init__
        settings = GameSettings()
        engine = GameEngine(settings=settings)

        # Validate game state after startup
        assert engine.game_state.level == 1
        assert engine.game_state.turn == 0
        assert engine.player is not None
        assert engine.player.cpu > 0

        # Validate map was generated
        assert len(engine.game_map.walls) > 0
        total_tiles = GameConfig.MAP_WIDTH * GameConfig.MAP_HEIGHT
        assert len(engine.game_map.walls) < total_tiles  # Not all walls

        # Validate enemies spawned
        assert len(engine.enemies) > 0
        for enemy in engine.enemies:
            assert enemy.cpu > 0
            assert enemy.position.is_valid(GameConfig.MAP_WIDTH, GameConfig.MAP_HEIGHT)

        # Validate level generator is properly initialized
        assert isinstance(engine.level_generator.room_generator, RoomGenerator)

        # Noise-based blind spots (shadows) were placed
        assert len(engine.game_map.blind_spots) > 0

    def test_new_game_with_bsp_generation(self):
        """Test New Game explicitly with BSP generation enabled."""
        settings = GameSettings()

        # Create game map and level generator with BSP
        game_map = GameMap(GameConfig.MAP_WIDTH, GameConfig.MAP_HEIGHT)
        level_generator = LevelGenerator(game_map, use_bsp=True)

        # Create engine with BSP level generator (generates level in __init__)
        engine = GameEngine(settings=settings, game_map=game_map, level_generator=level_generator)

        # Validate BSP-specific results
        assert isinstance(level_generator.room_generator, BSPRoomGenerator)
        assert len(level_generator.last_generated_rooms) > 0
        assert len(level_generator.corridor_tiles) > 0

        # Validate map connectivity (rooms should be connected)
        # Player should be spawned on a walkable tile
        player_pos = engine.player.position
        assert not game_map.is_wall(player_pos), f"Player spawned on wall at {player_pos}"

        # Spawn area (2,2 to 10,10) should have some walkable tiles
        spawn_area_has_floor = any(
            not game_map.is_wall(Position(x, y)) for x in range(2, 10) for y in range(2, 10)
        )
        assert spawn_area_has_floor, "Spawn area has no walkable tiles"

    def test_new_game_with_traditional_generation(self):
        """Test New Game with traditional (non-BSP) generation."""
        settings = GameSettings()

        # Create game map and level generator WITHOUT BSP
        game_map = GameMap(GameConfig.MAP_WIDTH, GameConfig.MAP_HEIGHT)
        level_generator = LevelGenerator(game_map, use_bsp=False)

        # Create engine with traditional level generator (generates level in __init__)
        engine = GameEngine(settings=settings, game_map=game_map, level_generator=level_generator)

        # Validate traditional generation was used
        assert isinstance(level_generator.room_generator, RoomGenerator)
        assert not isinstance(level_generator.room_generator, BSPRoomGenerator)

        # Validate map was generated correctly
        assert len(game_map.walls) > 0
        assert len(level_generator.last_generated_rooms) > 0

    def test_new_game_deterministic_generation(self):
        """
        Test that same seed produces identical game states.

        This validates RNG seeding works correctly for both traditional
        and BSP generation.
        """
        from rsp.core.state import GameStateManager

        # Create two games with same seed
        state_manager1 = GameStateManager()
        state_manager1.dungeon_seed = 12345
        engine1 = GameEngine(settings=GameSettings(), game_state_manager=state_manager1)

        state_manager2 = GameStateManager()
        state_manager2.dungeon_seed = 12345
        engine2 = GameEngine(settings=GameSettings(), game_state_manager=state_manager2)

        # Verify identical map generation
        assert engine1.game_map.walls == engine2.game_map.walls
        assert len(engine1.game_map.walls) > 0  # Ensure maps were generated

        # Verify identical enemy spawning
        assert len(engine1.enemies) == len(engine2.enemies)
        assert len(engine1.enemies) > 0  # Ensure enemies spawned

        # Verify enemy positions match (same seed = same random placement)
        enemy_positions_1 = sorted([(e.position.x, e.position.y) for e in engine1.enemies])
        enemy_positions_2 = sorted([(e.position.x, e.position.y) for e in engine2.enemies])
        assert enemy_positions_1 == enemy_positions_2

    def test_new_game_different_seeds_produce_variation(self):
        """Test that different seeds produce different maps."""
        # Generate multiple games - they should have different layouts
        # (since seed is randomized during __init__)
        engine1 = GameEngine(settings=GameSettings())
        walls_1 = engine1.game_map.walls.copy()

        engine2 = GameEngine(settings=GameSettings())
        walls_2 = engine2.game_map.walls.copy()

        # Should be different (extremely high probability with random seeds)
        # If this fails, it's astronomically unlikely but not a bug
        assert walls_1 != walls_2


class TestActualNewGameRenderingSmoke:
    """
    Smoke tests for actual runtime rendering pipeline.

    These tests catch runtime errors that only appear during actual gameplay:
    - Missing imports
    - Attribute errors during rendering
    - Mouse event handling bugs
    - Rendering pipeline issues
    - Config constant mismatches (CONSOLE_WIDTH vs SCREEN_WIDTH)

    Merged from test_actual_new_game_smoke.py
    """

    def test_input_handler_mouse_coordinate_conversion(self):
        """
        Test that InputHandler can convert mouse coordinates without errors.

        Specifically tests for bugs like:
        - GameConfig.CONSOLE_WIDTH (should be SCREEN_WIDTH)
        - GameConfig.CONSOLE_HEIGHT (should be SCREEN_HEIGHT)
        - pixel_x used twice instead of pixel_y
        """
        from unittest.mock import Mock, patch

        with patch("rsp.systems.audio.SoundManager"):
            from rsp.input.handler import InputHandler

            settings = GameSettings()
            engine = GameEngine(settings=settings, load_save=False)

            # Mock context with window dimensions
            mock_context = Mock()
            mock_context.recommended_console_size.return_value = (80, 50)
            mock_sdl_window = Mock()
            mock_sdl_window.size = (1280, 800)
            mock_context.sdl_window = mock_sdl_window
            engine.context = mock_context

            input_handler = InputHandler(engine)

            # Test various mouse positions
            test_positions = [
                (0, 0),  # Top-left
                (640, 400),  # Center
                (1279, 799),  # Bottom-right
                (100, 200),  # Random position
            ]

            for pixel_x, pixel_y in test_positions:
                mock_event = Mock()
                mock_event.position = Mock()
                mock_event.position.x = pixel_x
                mock_event.position.y = pixel_y

                try:
                    input_handler.handle_mouse_motion(mock_event)

                    # Verify correct conversion
                    expected_tile_x = pixel_x * GameConfig.SCREEN_WIDTH // 1280
                    expected_tile_y = pixel_y * GameConfig.SCREEN_HEIGHT // 800

                    assert (
                        engine.last_mouse_tile_x == expected_tile_x
                    ), f"Mouse X wrong: expected {expected_tile_x}, got {engine.last_mouse_tile_x}"
                    assert (
                        engine.last_mouse_tile_y == expected_tile_y
                    ), f"Mouse Y wrong: expected {expected_tile_y}, got {engine.last_mouse_tile_y}"

                except AttributeError as e:
                    error_str = str(e)
                    if "CONSOLE_WIDTH" in error_str or "CONSOLE_HEIGHT" in error_str:
                        pytest.fail(f"CRITICAL BUG: Using wrong config constants: {e}")
                    if "'GameConfig' has no attribute" in error_str:
                        pytest.fail(f"CRITICAL BUG: GameConfig attribute missing: {e}")
                    raise


class TestFullRenderingPipeline:
    """
    Render real frames from a real new game, with no exception swallowing.

    Each test fails on any exception from the renderer and checks that the
    player glyph was drawn, so a renderer that silently draws nothing also fails.
    Inventory and help overlays are covered in
    test_rendering_integration.py::TestGameRendererIntegration.
    """

    @staticmethod
    def _new_game(graphics_mode="glyphs"):
        settings = GameSettings()
        settings.graphics_mode = graphics_mode
        engine = GameEngine(settings=settings)
        console = tcod.console.Console(GameConfig.SCREEN_WIDTH, GameConfig.SCREEN_HEIGHT)
        renderer = GameRenderer(settings, context=None)
        return engine, console, renderer

    @staticmethod
    def _assert_player_drawn(console):
        assert (console.ch == ord(GameGlyphs.PLAYER)).any(), "player glyph not drawn"

    def test_render_first_frame_glyphs_mode(self):
        """Render the first frame in glyphs mode with the mouse over the map."""
        engine, console, renderer = self._new_game()
        engine.last_mouse_tile_x = 30
        engine.last_mouse_tile_y = 15

        renderer.render_game(console, engine, context=None)

        self._assert_player_drawn(console)

    def test_render_multiple_frames_with_mouse_movement(self):
        """Render several frames with the mouse at different tiles (info panel updates)."""
        engine, console, renderer = self._new_game()
        for mouse_x, mouse_y in [(10, 10), (50, 20), (5, 5), (35, 30), (15, 40)]:
            engine.last_mouse_tile_x = mouse_x
            engine.last_mouse_tile_y = mouse_y
            console.clear()
            renderer.render_game(console, engine, context=None)
            self._assert_player_drawn(console)

    def test_render_with_enemies_visible(self):
        """Render with an enemy next to the player and the mouse hovering it."""
        engine, console, renderer = self._new_game()
        enemy = engine.enemies[0]
        enemy.position.x = engine.player.position.x + 2
        enemy.position.y = engine.player.position.y
        engine.last_mouse_tile_x = enemy.position.x
        engine.last_mouse_tile_y = enemy.position.y

        renderer.render_game(console, engine, context=None)

        self._assert_player_drawn(console)

    def test_render_achievement_popup(self):
        """Render with an achievement popup active."""
        from rsp.systems.achievements import AchievementManager

        engine, console, renderer = self._new_game()
        AchievementManager._pending_popups = ["first_blood"]
        engine.achievement_popup_manager.update()
        assert engine.achievement_popup_manager.has_active_popup()

        renderer.render_game(console, engine, context=None)

        self._assert_player_drawn(console)

    def test_render_graphics_mode_without_context(self):
        """Graphics mode with no SDL context falls back without raising."""
        engine, console, renderer = self._new_game(graphics_mode="graphics")

        renderer.render_game(console, engine, context=None)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
