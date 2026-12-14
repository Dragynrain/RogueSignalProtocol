"""
Network moods in graphics mode: each network tints the terrain and gives the
walls' lit edges its own colour, so the four networks look different.
"""

import json
from unittest.mock import Mock

import numpy as np
import pytest

from rsp.core.config import GameConfig, GameSettings
from rsp.entities.base import Position
from rsp.rendering.graphics import GraphicsMapRenderer
from rsp.rendering.tiles import TileManager


def _moods():
    with open("graphics_tiles.json", encoding="utf-8") as f:
        return json.load(f)["moods"]


class TestMoodConfig:
    def test_every_network_has_a_mood(self):
        GameConfig.load_from_json()
        names = {c["name"] for c in GameConfig.get_network_configs().values()}
        moods = _moods()
        assert names <= set(moods)
        for name in names:
            assert len(moods[name]["terrain_tint"]) == 3 and len(moods[name]["edge_color"]) == 3

    def test_moods_differ(self):
        moods = [v for k, v in _moods().items() if not k.startswith("_")]
        edges = {tuple(m["edge_color"]) for m in moods}
        assert len(edges) == len(moods)


class TestTileManagerMood:
    @staticmethod
    def _manager():
        ctx = Mock()
        ctx.sdl_renderer = Mock()
        ctx.sdl_window = None
        settings = GameSettings()
        settings.graphics_mode = "graphics"
        settings.ui_scale = "normal"
        return TileManager(ctx, settings)

    def test_wall_edge_takes_the_given_colour(self):
        tm = self._manager()
        px = tm.wall_pixels((False, True, False, False), edge_color=(1, 2, 3))
        assert tuple(px[0, tm.tile_width // 2, :3]) == (1, 2, 3)

    def test_mood_lookup_fails_fast(self):
        tm = self._manager()
        with pytest.raises(KeyError):
            tm.mood("No Such Network")


class TestRendererUsesMood:
    def _renderer(self, mood):
        tm = Mock()
        tm.get_wall_tile = Mock(side_effect=lambda key, edge_color=None: ("wall", key, edge_color))
        tm.get_floor_tile = Mock(side_effect=lambda x, y: ("floor", x, y))
        tm.get_blind_tile = Mock(side_effect=lambda key: ("blind", key))
        tm.mood = Mock(return_value=mood)
        return GraphicsMapRenderer(tile_manager=tm, context=Mock(), settings=Mock())

    def test_wall_uses_the_network_edge_colour(self):
        mood = {"terrain_tint": [255, 220, 220], "edge_color": [9, 8, 7]}
        r = self._renderer(mood)
        game = Mock()
        game.game_map.is_wall = lambda p: (p.x, p.y) == (5, 5)
        game.game_map.is_blind_spot = lambda p: False
        game.game_state.level = 3
        assert r._terrain_texture(game, Position(5, 5))[2] == (9, 8, 7)


class TestRecolourLit:
    def test_lit_pixels_take_the_new_colour_and_keep_their_brightness_order(self):
        from rsp.rendering.terrain_tiles import recolour_lit

        px = np.zeros((1, 4, 4), np.uint8)
        px[..., 3] = 255
        px[0, 0, :3] = (31, 248, 246)  # the default edge colour
        px[0, 1, :3] = (48, 225, 237)  # a slightly darker lit band
        px[0, 2, :3] = (12, 25, 73)  # dark face, untouched
        out = recolour_lit(px, (31, 248, 246), (150, 126, 255))
        assert tuple(out[0, 0, :3]) == (150, 126, 255)
        assert tuple(out[0, 2, :3]) == (12, 25, 73)
        assert out[0, 1, :3].sum() < out[0, 0, :3].sum() and tuple(out[0, 1, :3]) != (48, 225, 237)

    def test_same_colour_is_a_no_op(self):
        from rsp.rendering.terrain_tiles import recolour_lit

        px = np.full((2, 2, 4), 255, np.uint8)
        px[..., :3] = (31, 248, 246)
        assert np.array_equal(recolour_lit(px, (31, 248, 246), (31, 248, 246)), px)


class TestWallFaceTakesTheMood:
    def test_no_default_cyan_left_in_a_mood_wall(self):
        tm = TestTileManagerMood._manager()
        default = tuple(tm.tile_mappings["terrain"]["wall"]["edge_color"])
        px = tm.wall_pixels((True, True, True, True), edge_color=(150, 126, 255))
        assert not np.all(px[..., :3] == default, axis=-1).any()
