#!/usr/bin/env python3
"""
Unit tests for game_input.py mouse handling and bounds checking.

Tests focus on:
- Mouse coordinate conversion (pixel → viewport → world)
- Bounds checking at multiple levels (screen, viewport, world)
- Mouse motion handlers (look mode, targeting, gameplay)
- Mouse wheel handlers (inventory, lore viewer)
- Edge cases and out-of-bounds handling
"""

from unittest.mock import Mock, patch

import pytest
import tcod.event

from rsp.core.config import GameConfig
from rsp.entities.base import Position
from rsp.input.coordinates import InputCoordinateConverter
from rsp.input.handler import InputHandler


def create_mock_game():
    """Create a mock game object for testing."""
    game = Mock()

    # Player
    game.player = Mock()
    game.player.x = 25
    game.player.y = 25
    game.player.inventory_manager = Mock()
    game.player.inventory_manager.equipped_exploits = []
    game.player.inventory_manager.get_display_items = Mock(return_value=[])

    # Game state
    game.game_over = False
    game.show_help = False
    game.show_lore_viewer = False
    game.show_inventory = False
    game.show_achievements = False
    game.targeting_mode = False
    game.look_mode = False
    game.look_cursor_position = Position(25, 25)
    game.cursor_position = Position(25, 25)
    game.inventory_scroll_offset = 0  # Add for mouse wheel tests
    game.look_mode_mouse_last_update = 0.0  # Throttle timer for look mode mouse

    # Settings
    game.settings = Mock()
    game.settings.graphics_mode = "glyph"

    # Mocks
    game.game_map = Mock()
    game.game_map.width = GameConfig.MAP_WIDTH
    game.game_map.height = GameConfig.MAP_HEIGHT
    game.message_log = Mock()
    game.sound_manager = Mock()
    game.dialogue_state = Mock()
    game.dialogue_state.is_active = Mock(return_value=False)
    game.story_fragment_manager = Mock()
    game.story_fragment_manager.get_discovered_fragments = Mock(return_value=[])

    # Camera offset
    game.last_camera_offset = Position(0, 0)

    # No window. A bare Mock here would make get_window_dimensions unpack a Mock and raise,
    # so every glyph-mode conversion returned None through the error path.
    game.context = None

    return game


class TestMouseTileBoundsChecking:
    """Test _is_valid_mouse_tile() bounds checking."""

    def test_valid_tile_coordinates(self):
        """Test that valid tile coordinates return True."""
        game = create_mock_game()
        handler = InputHandler(game)

        # Test corners and center
        assert handler._is_valid_mouse_tile(0, 0) is True
        assert handler._is_valid_mouse_tile(79, 0) is True
        assert handler._is_valid_mouse_tile(0, 49) is True
        assert handler._is_valid_mouse_tile(79, 49) is True
        assert handler._is_valid_mouse_tile(40, 25) is True

    def test_out_of_bounds_negative(self):
        """Test that negative coordinates return False."""
        game = create_mock_game()
        handler = InputHandler(game)

        assert handler._is_valid_mouse_tile(-1, 0) is False
        assert handler._is_valid_mouse_tile(0, -1) is False
        assert handler._is_valid_mouse_tile(-1, -1) is False

    def test_out_of_bounds_too_large(self):
        """Test that coordinates beyond screen bounds return False."""
        game = create_mock_game()
        handler = InputHandler(game)

        assert handler._is_valid_mouse_tile(80, 0) is False
        assert handler._is_valid_mouse_tile(0, 50) is False
        assert handler._is_valid_mouse_tile(80, 50) is False
        assert handler._is_valid_mouse_tile(100, 100) is False


class TestMousePixelToWorldConversion:
    """Test InputCoordinateConverter.pixel_to_world_position() coordinate conversion and bounds."""

    def test_glyph_mode_conversion_valid_coords(self):
        """Test pixel to world conversion in glyph mode with valid coordinates."""
        game = create_mock_game()
        game.settings.graphics_mode = "glyph"
        game.last_camera_offset = Position(10, 10)

        renderer = None  # Not needed for glyph mode

        # Get status bar height and viewport dimensions
        status_bar_height = GameConfig.STATUS_BAR_HEIGHT()
        viewport_width = GameConfig.VIEWPORT_WIDTH("glyph")

        # Return a tile position that's well within viewport bounds
        # Tile position must be: status_bar + viewport_y, and < viewport_width
        valid_tile_x = min(10, viewport_width - 1)  # Safe X within viewport
        valid_tile_y = status_bar_height + 5  # 5 tiles into viewport

        with patch(
            "rsp.input.coordinates.InputCoordinateConverter.get_window_dimensions",
            return_value=(800, 600),
        ):
            with patch(
                "rsp.input.coordinates.CoordinateHelpers.pixel_to_char_coords",
                return_value=(valid_tile_x, valid_tile_y),
            ):
                world_pos = InputCoordinateConverter.pixel_to_world_position(
                    400, 300, renderer, game, "glyph"
                )

                # Viewport (tile_x, 5) plus camera (10, 10)
                assert world_pos == Position(valid_tile_x + 10, 5 + 10)

    def test_glyph_mode_out_of_viewport_bounds(self):
        """Test that clicks outside viewport return None."""
        game = create_mock_game()
        game.settings.graphics_mode = "glyph"

        renderer = None

        # Click in status bar (y=0, which is < status bar height)
        with patch(
            "rsp.input.coordinates.CoordinateHelpers.pixel_to_char_coords", return_value=(40, 0)
        ):
            world_pos = InputCoordinateConverter.pixel_to_world_position(
                400, 10, renderer, game, "glyph"
            )

            # Should return None (in status bar, not gameplay area)
            assert world_pos is None

    def test_glyph_mode_out_of_world_bounds(self):
        """Test that clicks resulting in invalid world coords return None."""
        game = create_mock_game()
        game.settings.graphics_mode = "glyph"
        game.last_camera_offset = Position(0, 0)

        renderer = None

        # A tile inside the viewport whose world position falls off the map: the camera is
        # pushed past the right edge so viewport x 1 lands at MAP_WIDTH.
        game.last_camera_offset = Position(GameConfig.MAP_WIDTH - 1, 1)
        with patch(
            "rsp.input.coordinates.CoordinateHelpers.pixel_to_char_coords",
            return_value=(1, GameConfig.STATUS_BAR_HEIGHT() + 1),
        ):
            world_pos = InputCoordinateConverter.pixel_to_world_position(
                800, 600, renderer, game, "glyph"
            )

            # Should return None (outside world bounds)
            assert world_pos is None

    def test_graphics_mode_without_renderer_returns_none(self):
        """Test that graphics mode without renderer returns None."""
        game = create_mock_game()
        game.settings.graphics_mode = "graphics"

        renderer = None  # No renderer

        world_pos = InputCoordinateConverter.pixel_to_world_position(
            400, 300, renderer, game, "graphics"
        )

        # Should return None and log error
        assert world_pos is None

    def test_graphics_mode_with_renderer(self):
        """Test pixel to world conversion in graphics mode."""
        game = create_mock_game()
        game.settings.graphics_mode = "graphics"
        game.last_camera_offset = Position(5, 5)

        # Mock renderer with tile manager
        mock_renderer = Mock()
        mock_renderer.tile_manager = Mock()
        mock_renderer.tile_manager.tile_width = 32
        mock_renderer.tile_manager.tile_height = 32
        mock_renderer.context.sdl_renderer.output_size = (1920, 1080)

        # Mock the coordinate conversion
        with patch(
            "rsp.input.coordinates.CoordinateHelpers.pixel_to_sprite_grid", return_value=(15, 15)
        ):
            world_pos = InputCoordinateConverter.pixel_to_world_position(
                480, 480, mock_renderer, game, "graphics"
            )

            # Sprite grid (15, 15) minus the status bar rows, plus camera (5, 5)
            assert world_pos == Position(15 + 5, 15 - GameConfig.STATUS_BAR_HEIGHT() + 5)

    def test_viewport_bounds_checking(self):
        """Test that viewport coordinates are validated correctly."""
        game = create_mock_game()
        game.settings.graphics_mode = "glyph"
        game.last_camera_offset = Position(0, 0)

        renderer = None

        # Test viewport x bounds
        with patch(
            "rsp.input.coordinates.CoordinateHelpers.pixel_to_char_coords", return_value=(-5, 10)
        ):
            assert (
                InputCoordinateConverter.pixel_to_world_position(0, 200, renderer, game, "glyph")
                is None
            )

        # Test viewport x upper bound (depends on VIEWPORT_WIDTH)
        viewport_width = GameConfig.VIEWPORT_WIDTH("glyph")
        with patch(
            "rsp.input.coordinates.CoordinateHelpers.pixel_to_char_coords",
            return_value=(viewport_width + 10, 10),
        ):
            assert (
                InputCoordinateConverter.pixel_to_world_position(900, 200, renderer, game, "glyph")
                is None
            )

    def test_world_bounds_checking(self):
        """Test that world coordinates are validated against map bounds."""
        game = create_mock_game()
        game.settings.graphics_mode = "glyph"
        game.last_camera_offset = Position(GameConfig.MAP_WIDTH - 5, GameConfig.MAP_HEIGHT - 5)

        renderer = None

        # Click that would put world coords beyond map width
        with patch(
            "rsp.input.coordinates.CoordinateHelpers.pixel_to_char_coords", return_value=(20, 10)
        ):
            world_pos = InputCoordinateConverter.pixel_to_world_position(
                600, 200, renderer, game, "glyph"
            )

            # camera_x + 20 is past MAP_WIDTH, so the click is rejected
            assert world_pos is None


class TestLookModeMouseHandlers:
    """Test look mode mouse motion handling."""

    def test_look_mode_mouse_updates_cursor(self):
        """Test that mouse motion in look mode updates cursor position."""
        game = create_mock_game()
        game.look_mode = True
        game.settings.graphics_mode = "glyph"
        game.last_camera_offset = Position(0, 0)

        handler = InputHandler(game)

        # Create mouse motion event
        event = Mock()
        event.position = Mock()
        event.position.x = 400
        event.position.y = 300

        with patch(
            "rsp.input.coordinates.InputCoordinateConverter.pixel_to_world_position",
            return_value=Position(20, 15),
        ):
            handler._handle_look_mode_mouse_motion(event)

            # Cursor should be updated
            assert game.look_cursor_position.x == 20
            assert game.look_cursor_position.y == 15

    def test_look_mode_invalid_position_ignored(self):
        """Test that invalid mouse positions don't crash look mode."""
        game = create_mock_game()
        game.look_mode = True
        original_cursor = Position(10, 10)
        game.look_cursor_position = original_cursor

        handler = InputHandler(game)

        event = Mock()
        event.position = Mock()
        event.position.x = -100  # Out of bounds
        event.position.y = -100

        with patch(
            "rsp.input.coordinates.InputCoordinateConverter.pixel_to_world_position",
            return_value=None,
        ):
            handler._handle_look_mode_mouse_motion(event)

            # Cursor should remain unchanged
            assert game.look_cursor_position == original_cursor


class TestTargetingMouseHandlers:
    """Test targeting mode mouse motion handling."""

    def test_targeting_mode_mouse_updates_cursor(self):
        """Test that mouse motion in targeting mode updates cursor position."""
        game = create_mock_game()
        game.targeting_mode = True
        game.settings.graphics_mode = "glyph"
        game.last_camera_offset = Position(0, 0)

        handler = InputHandler(game)

        event = Mock()
        event.position = Mock()
        event.position.x = 500
        event.position.y = 400

        with patch(
            "rsp.input.coordinates.InputCoordinateConverter.pixel_to_world_position",
            return_value=Position(30, 25),
        ):
            handler._handle_targeting_mouse_motion(event)

            # Targeting cursor should be updated
            assert game.cursor_position.x == 30
            assert game.cursor_position.y == 25

    def test_targeting_mode_invalid_position_ignored(self):
        """Test that invalid positions don't crash targeting mode."""
        game = create_mock_game()
        game.targeting_mode = True
        original_cursor = Position(15, 15)
        game.cursor_position = original_cursor

        handler = InputHandler(game)

        event = Mock()
        event.position = Mock()
        event.position.x = 10000
        event.position.y = 10000

        with patch(
            "rsp.input.coordinates.InputCoordinateConverter.pixel_to_world_position",
            return_value=None,
        ):
            handler._handle_targeting_mouse_motion(event)

            # Cursor should remain unchanged
            assert game.cursor_position == original_cursor


class TestMouseWheelHandlers:
    """Test mouse wheel handling in various UI states."""

    def test_inventory_mouse_wheel_scrolls(self):
        """Test that mouse wheel scrolls inventory."""
        game = create_mock_game()
        game.show_inventory = True
        game.inventory_scroll_offset = 0
        game.player.inventory_manager.equipped_exploits = ["exploit1", "exploit2"]
        game.player.inventory_manager.get_display_items = Mock(
            return_value=[Mock(), Mock(), Mock()]
        )

        handler = InputHandler(game)

        # Mock mouse wheel event (scroll down)
        event = Mock()
        event.y = -1  # Scroll down

        handler._handle_inventory_mouse_wheel(event)

        # Scroll offset should increase
        assert game.inventory_scroll_offset > 0

    def test_mouse_wheel_no_crash_with_empty_inventory(self):
        """Test that mouse wheel doesn't crash with empty inventory."""
        game = create_mock_game()
        game.show_inventory = True
        game.inventory_scroll_offset = 0
        game.player.inventory_manager.equipped_exploits = []
        game.player.inventory_manager.get_display_items = Mock(return_value=[])

        handler = InputHandler(game)

        event = Mock()
        event.y = -1

        # Nothing to scroll: the wheel is not consumed and the offset stays at the top
        assert handler._handle_inventory_mouse_wheel(event) is False
        assert game.inventory_scroll_offset == 0


class TestMouseMotionIntegration:
    """Integration tests for mouse motion handling."""

    def test_handle_mouse_motion_routes_to_look_mode(self):
        """Test that handle_mouse_motion routes to look mode handler."""
        game = create_mock_game()
        game.look_mode = True

        handler = InputHandler(game)

        event = Mock(spec=tcod.event.MouseMotion)
        event.position = Mock()
        event.position.x = 400
        event.position.y = 300

        with patch.object(handler, "_handle_look_mode_mouse_motion") as mock_handler:
            with patch(
                "rsp.input.coordinates.InputCoordinateConverter.get_window_dimensions",
                return_value=(800, 600),
            ):
                with patch(
                    "rsp.input.coordinates.CoordinateHelpers.pixel_to_char_coords",
                    return_value=(40, 25),
                ):
                    handler.handle_mouse_motion(event)
                    mock_handler.assert_called_once()

    def test_handle_mouse_motion_routes_to_targeting(self):
        """Test that handle_mouse_motion routes to targeting handler."""
        game = create_mock_game()
        game.targeting_mode = True
        game.look_mode = False

        handler = InputHandler(game)

        event = Mock(spec=tcod.event.MouseMotion)
        event.position = Mock()
        event.position.x = 400
        event.position.y = 300

        with patch.object(handler, "_handle_targeting_mouse_motion") as mock_handler:
            with patch(
                "rsp.input.coordinates.InputCoordinateConverter.get_window_dimensions",
                return_value=(800, 600),
            ):
                with patch(
                    "rsp.input.coordinates.CoordinateHelpers.pixel_to_char_coords",
                    return_value=(40, 25),
                ):
                    handler.handle_mouse_motion(event)
                    mock_handler.assert_called_once()

    def test_handle_mouse_motion_routes_to_inventory(self):
        """Test that handle_mouse_motion routes to inventory handler."""
        game = create_mock_game()
        game.show_inventory = True
        game.look_mode = False
        game.targeting_mode = False

        handler = InputHandler(game)

        event = Mock(spec=tcod.event.MouseMotion)
        event.position = Mock()
        event.position.x = 400
        event.position.y = 300

        with patch.object(handler, "_handle_inventory_mouse_motion") as mock_handler:
            with patch(
                "rsp.input.coordinates.InputCoordinateConverter.get_window_dimensions",
                return_value=(800, 600),
            ):
                with patch(
                    "rsp.input.coordinates.CoordinateHelpers.pixel_to_char_coords",
                    return_value=(40, 25),
                ):
                    handler.handle_mouse_motion(event)
                    mock_handler.assert_called_once()


class TestMouseWheelIntegration:
    """Integration tests for mouse wheel handling."""

    def test_handle_mouse_wheel_routes_to_inventory(self):
        """Test that handle_mouse_wheel routes to inventory handler."""
        game = create_mock_game()
        game.show_inventory = True
        game.player.inventory_manager.get_display_items = Mock(return_value=[Mock()])

        handler = InputHandler(game)

        event = Mock(spec=tcod.event.MouseWheel)
        event.y = -1

        with patch.object(handler, "_handle_inventory_mouse_wheel") as mock_handler:
            handler.handle_mouse_wheel(event)
            mock_handler.assert_called_once()

    def test_handle_mouse_wheel_routes_to_lore_viewer(self):
        """Test that handle_mouse_wheel routes to lore viewer handler."""
        game = create_mock_game()
        game.show_lore_viewer = True
        game.show_inventory = False

        # Mock lore menu
        mock_lore_menu = Mock()
        mock_lore_menu.handle_mouse_wheel = Mock(return_value=True)

        mock_renderer = Mock()
        # Mock the renderer's lore menu method (shared instance)
        mock_renderer._get_or_create_lore_menu = Mock(return_value=mock_lore_menu)
        handler = InputHandler(game, mock_renderer)

        event = Mock(spec=tcod.event.MouseWheel)
        event.y = -1

        result = handler.handle_mouse_wheel(event)

        # Verify lore menu's handle_mouse_wheel was called
        assert result is True
        mock_lore_menu.handle_mouse_wheel.assert_called_once_with(event)


class TestEdgeCasesAndErrorHandling:
    """Test edge cases and error handling in mouse input."""

    def test_mouse_conversion_handles_exception(self):
        """Test that exceptions in coordinate conversion are handled gracefully."""
        game = create_mock_game()
        game.settings.graphics_mode = "glyph"

        renderer = None

        # Mock CoordinateHelpers to raise an exception
        with patch(
            "rsp.input.coordinates.CoordinateHelpers.pixel_to_char_coords",
            side_effect=Exception("Test error"),
        ):
            # Should return None, not crash
            world_pos = InputCoordinateConverter.pixel_to_world_position(
                400, 300, renderer, game, "glyph"
            )
            assert world_pos is None

    def test_mouse_motion_with_no_game_settings(self):
        """Test mouse handling when game.settings is missing."""
        game = create_mock_game()
        del game.settings  # Remove settings

        renderer = None

        # Should default to glyph mode and not crash
        with patch(
            "rsp.input.coordinates.CoordinateHelpers.pixel_to_char_coords", return_value=(10, 10)
        ):
            world_pos = InputCoordinateConverter.pixel_to_world_position(
                400, 300, renderer, game, "glyph"  # Explicitly pass "glyph" as fallback
            )
            # Settings are not consulted; camera (0, 0) plus viewport (10, 10 - status bar)
            assert world_pos == Position(10, 10 - GameConfig.STATUS_BAR_HEIGHT())

    def test_camera_offset_fallback_calculation(self):
        """Test that camera offset is calculated when last_camera_offset is missing."""
        game = create_mock_game()
        game.settings.graphics_mode = "glyph"
        game.last_camera_offset = None  # No cached camera offset
        game.player.x = 40
        game.player.y = 30

        renderer = None

        with patch(
            "rsp.input.coordinates.CoordinateHelpers.pixel_to_char_coords", return_value=(15, 15)
        ):
            world_pos = InputCoordinateConverter.pixel_to_world_position(
                400, 300, renderer, game, "glyph"
            )

            # Fallback camera centres on the player, clamped to the map:
            # x: 40 - vw//2 clamped by MAP_WIDTH - vw (map narrower than viewport) -> 0
            # y: 30 - vh//2 clamped to MAP_HEIGHT - vh
            vw = GameConfig.VIEWPORT_WIDTH("glyph")
            vh = GameConfig.VIEWPORT_HEIGHT("glyph")
            camera_x = max(0, min(GameConfig.MAP_WIDTH - vw, 40 - vw // 2))
            camera_y = max(0, min(GameConfig.MAP_HEIGHT - vh, 30 - vh // 2))
            assert (camera_x, camera_y) != (0, 0), "pick a player position that moves the camera"
            assert world_pos == Position(
                15 + camera_x, 15 - GameConfig.STATUS_BAR_HEIGHT() + camera_y
            )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
