#!/usr/bin/env python3
"""
Critical tests for rendering coordinate system conversions.

Console character, window pixel and sprite grid conversions. center_box,
clamp_bounds and set_alpha_region are tested on a real console in
test_coordinate_helpers.py.

Context: These bugs caused significant debugging time. This test suite
prevents regression and catches issues early in development.

Reference: .claude/TCOD_GUIDE.md section on coordinate systems
"""

import pytest

from rsp.rendering.coordinates import CoordinateHelpers


class TestCharToPixelConversion:
    """Test console character to pixel coordinate conversion."""

    @pytest.mark.parametrize(
        "console_x,console_y,window_w,window_h,expected_x,expected_y",
        [
            (10, 5, 1920, 1080, 240, 108),  # Standard 1080p
            (40, 25, 3840, 2160, 1920, 1080),  # 4K resolution
            (0, 0, 1280, 800, 0, 0),  # Origin
            (79, 49, 1920, 1080, 1896, 1058),  # Bottom-right corner
        ],
    )
    def test_char_to_pixel_conversion(
        self, console_x, console_y, window_w, window_h, expected_x, expected_y
    ):
        """Test console char to pixel conversion with various resolutions."""
        pixel_x, pixel_y = CoordinateHelpers.char_to_pixel_coords(
            console_x=console_x, console_y=console_y, window_width=window_w, window_height=window_h
        )

        assert pixel_x == expected_x, f"Expected pixel_x={expected_x}, got {pixel_x}"
        assert pixel_y == expected_y, f"Expected pixel_y={expected_y}, got {pixel_y}"


class TestPixelToCharConversion:
    """Test pixel to console character coordinate conversion."""

    @pytest.mark.parametrize(
        "pixel_x,pixel_y,window_w,window_h,expected_x,expected_y",
        [
            (400, 300, 1280, 800, 25, 18),  # Standard click
            (9999, 9999, 1280, 800, 79, 49),  # Beyond bounds - clamps
            (-100, -200, 1280, 800, 0, 0),  # Negative - clamps to origin
            (0, 0, 1920, 1080, 0, 0),  # Origin
        ],
    )
    def test_pixel_to_char_conversion(
        self, pixel_x, pixel_y, window_w, window_h, expected_x, expected_y
    ):
        """Test pixel to console char conversion with various cases."""
        tile_x, tile_y = CoordinateHelpers.pixel_to_char_coords(
            pixel_x=pixel_x, pixel_y=pixel_y, window_width=window_w, window_height=window_h
        )

        assert tile_x == expected_x, f"Expected tile_x={expected_x}, got {tile_x}"
        assert tile_y == expected_y, f"Expected tile_y={expected_y}, got {tile_y}"


class TestPixelToSpriteGrid:
    """Test pixel to sprite grid conversion for graphics mode."""

    def test_pixel_to_sprite_grid_player_position(self):
        """Test converting player sprite position."""
        # Player at viewport (13, 11) with 97x80 tiles renders at (1261, 880)
        grid_x, grid_y = CoordinateHelpers.pixel_to_sprite_grid(
            pixel_x=1261, pixel_y=880, sprite_tile_width=97, sprite_tile_height=80
        )

        assert grid_x == 13, "Should convert back to grid x=13"
        assert grid_y == 11, "Should convert back to grid y=11"

    def test_pixel_to_sprite_grid_origin(self):
        """Test sprite grid conversion at origin."""
        grid_x, grid_y = CoordinateHelpers.pixel_to_sprite_grid(
            pixel_x=0, pixel_y=0, sprite_tile_width=100, sprite_tile_height=80
        )

        assert grid_x == 0
        assert grid_y == 0

    def test_pixel_to_sprite_grid_high_resolution(self):
        """Test sprite grid with large tiles (4K resolution)."""
        # 4K window with large sprite tiles
        grid_x, grid_y = CoordinateHelpers.pixel_to_sprite_grid(
            pixel_x=2000, pixel_y=1600, sprite_tile_width=200, sprite_tile_height=160
        )

        assert grid_x == 10  # 2000 / 200
        assert grid_y == 10  # 1600 / 160

    def test_pixel_to_sprite_grid_fractional_position(self):
        """Test that fractional grid positions round down."""
        # Click at pixel 150 with tile width 100 -> grid 1 (not 1.5)
        grid_x, grid_y = CoordinateHelpers.pixel_to_sprite_grid(
            pixel_x=150, pixel_y=125, sprite_tile_width=100, sprite_tile_height=100
        )

        assert grid_x == 1, "Should truncate to grid 1"
        assert grid_y == 1, "Should truncate to grid 1"


class TestCoordinateSystemIntegration:
    """
    Integration tests for coordinate systems working together.

    Tests the full pipeline: console -> pixel -> sprite grid
    """

    def test_round_trip_char_to_pixel_to_char(self):
        """Test converting char->pixel->char returns same position."""
        original_x, original_y = 40, 25
        window_w, window_h = 1920, 1080

        # Convert to pixels
        pixel_x, pixel_y = CoordinateHelpers.char_to_pixel_coords(
            original_x, original_y, window_w, window_h
        )

        # Convert back to chars
        tile_x, tile_y = CoordinateHelpers.pixel_to_char_coords(
            pixel_x, pixel_y, window_w, window_h
        )

        assert tile_x == original_x, "Round trip should preserve X"
        assert tile_y == original_y, "Round trip should preserve Y"

    def test_sprite_grid_matches_viewport_coordinates(self):
        """Test sprite grid coordinates align with viewport."""
        # Viewport uses sprite tiles - ensure conversion is consistent
        viewport_x, viewport_y = 13, 11
        tile_width, tile_height = 97, 80

        # Sprite at viewport position
        pixel_x = viewport_x * tile_width
        pixel_y = viewport_y * tile_height

        # Convert back
        grid_x, grid_y = CoordinateHelpers.pixel_to_sprite_grid(
            pixel_x, pixel_y, tile_width, tile_height
        )

        assert grid_x == viewport_x
        assert grid_y == viewport_y


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
