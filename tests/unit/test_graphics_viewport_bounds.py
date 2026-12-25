"""
The graphics map view: its size in tiles comes from the window and the tile
size, it ends above the bottom panel, and both mouse input and terrain drawing
use that same size rather than the 55x44 glyph grid.
"""

from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from rsp.core.config import GameConfig
from rsp.entities.base import Position
from rsp.input.coordinates import InputCoordinateConverter


@pytest.mark.parametrize(
    "window,tile",
    [
        ((1700, 960), 64),
        ((1920, 1080), 64),
        ((1280, 800), 64),
        ((3840, 2160), 128),
        ((1366, 768), 48),
    ],
)
def test_last_map_row_ends_above_the_bottom_panel(window, tile):
    rows = GameConfig.VIEWPORT_HEIGHT("graphics", tile, window[1])
    map_bottom = (GameConfig.STATUS_BAR_HEIGHT() + rows) * tile
    panel_top = window[1] * GameConfig.PANEL_Y() // GameConfig.SCREEN_HEIGHT
    assert map_bottom <= panel_top
    assert map_bottom + tile > panel_top  # and no whole row is wasted


def test_example_from_the_report():
    """At 1700x960 the 13th row ended at pixel 896, under the panel at 864."""
    assert GameConfig.VIEWPORT_HEIGHT("graphics", 64, 960) == 12


def _renderer(window=(1920, 1080), tile=64):
    sdl = SimpleNamespace(output_size=window)
    context = SimpleNamespace(sdl_renderer=sdl, sdl_window=SimpleNamespace(size=window))
    return SimpleNamespace(
        context=context, tile_manager=SimpleNamespace(tile_width=tile, tile_height=tile)
    )


def _game():
    return SimpleNamespace(last_camera_offset=Position(0, 0), player=SimpleNamespace(x=0, y=0))


class TestClicksOnPanels:
    def test_click_on_the_right_panel_is_not_a_map_click(self):
        # 1920 wide: the map area ends at 1920 * 55 / 80 = 1320
        pos = InputCoordinateConverter.pixel_to_world_position(
            1500, 300, _renderer(), _game(), "graphics"
        )
        assert pos is None

    def test_click_on_the_bottom_panel_is_not_a_map_click(self):
        # 1080 tall: the bottom panel starts at 1080 * 45 / 50 = 972
        pos = InputCoordinateConverter.pixel_to_world_position(
            300, 1000, _renderer(), _game(), "graphics"
        )
        assert pos is None

    def test_click_on_the_map_still_works(self):
        pos = InputCoordinateConverter.pixel_to_world_position(
            64 * 3 + 5, 64 * 4 + 5, _renderer(), _game(), "graphics"
        )
        assert pos == Position(3, 4 - GameConfig.STATUS_BAR_HEIGHT())


def test_terrain_loop_covers_only_the_graphics_viewport():
    """Terrain and nodes were visited over the 55x44 glyph grid in graphics mode."""
    from rsp.rendering import graphics
    from rsp.rendering.graphics import GraphicsMapRenderer

    settings = Mock(graphics_mode="graphics", reduced_motion=True)
    context = Mock()
    context.sdl_renderer.output_size = (1920, 1080)
    tiles = Mock(tile_width=64, tile_height=64)
    r = GraphicsMapRenderer(tile_manager=tiles, context=context, settings=settings)
    game = Mock()
    game.player.x, game.player.y = 25, 25
    game.player.get_vision_range.return_value = 8
    game.look_mode = False
    visited = []

    def can_render(_game, pos, _range):
        visited.append((pos.x, pos.y))
        return False

    with (
        patch.object(graphics, "can_render_at_position", side_effect=can_render),
        patch.object(r, "_mood", return_value={"terrain_tint": (255, 255, 255)}),
    ):
        game.game_map.explored_tiles = set()
        try:
            r.render_sprites_layer(game)
        except Exception:
            pass  # only the terrain loop matters here
    width, height = r.viewport_size()
    assert (width, height) == (20, 14)
    assert visited and len(set(visited)) <= width * height
