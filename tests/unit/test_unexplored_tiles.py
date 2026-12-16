"""
Unexplored map tiles in graphics mode: a faint static pattern instead of plain
black, so the unknown part of the network reads as network, not an empty window.
"""

import json
from unittest.mock import Mock

import numpy as np

from rsp.core.config import GameSettings
from rsp.rendering.terrain_tiles import unexplored_pattern

BASE, DOT = (4, 5, 16), (14, 18, 44)


class TestUnexploredPattern:
    def test_only_base_and_dot_colours_fully_opaque(self):
        px = unexplored_pattern(32, 32, BASE, DOT, density=0.05, seed=1)
        assert px.shape == (32, 32, 4) and np.all(px[..., 3] == 255)
        rgb = px[..., :3].reshape(-1, 3)
        assert all(tuple(c) in (BASE, DOT) for c in rgb)

    def test_density_roughly_respected(self):
        px = unexplored_pattern(64, 64, BASE, DOT, density=0.05, seed=3)
        share = np.all(px[..., :3] == DOT, axis=-1).mean()
        assert 0.02 < share < 0.09

    def test_seed_makes_variants_and_is_stable(self):
        a = unexplored_pattern(32, 32, BASE, DOT, density=0.05, seed=1)
        b = unexplored_pattern(32, 32, BASE, DOT, density=0.05, seed=2)
        assert not np.array_equal(a, b)
        assert np.array_equal(a, unexplored_pattern(32, 32, BASE, DOT, density=0.05, seed=1))


class TestUnexploredConfig:
    def test_configured(self):
        with open("graphics_tiles.json", encoding="utf-8") as f:
            u = json.load(f)["unexplored"]
        assert len(u["base"]) == 3 and len(u["dot"]) == 3
        assert 0 < u["density"] < 0.2 and u["variants"] >= 1


class TestRememberedFloorStandsOut:
    def test_remembered_floor_is_between_unexplored_and_visible(self):
        """Rooms the player has left must not look like places never visited."""
        from PIL import Image

        from rsp.utils.colors import ColorManager

        with open("graphics_tiles.json", encoding="utf-8") as f:
            u = json.load(f)["unexplored"]
        floor = np.array(Image.open("graphics/rsp/floor.png").convert("RGB"), float).mean((0, 1))
        remembered = floor * np.array(ColorManager.get_tint_color("explored")) / 255
        unexplored = np.array(u["base"]) * (1 - u["density"]) + np.array(u["dot"]) * u["density"]
        assert remembered.sum() >= 2.5 * unexplored.sum()
        assert remembered.sum() <= 0.65 * floor.sum()


class TestRendererDrawsUnexplored:
    def test_unexplored_tiles_get_the_pattern(self):
        from rsp.core.engine import GameEngine
        from rsp.rendering.graphics import GraphicsMapRenderer

        settings = GameSettings()
        settings.graphics_mode = "graphics"
        tm = Mock()
        tm.tile_width = tm.tile_height = 32
        tm.glow_margin = Mock(return_value=8)
        with open("graphics_tiles.json", encoding="utf-8") as f:
            data = json.load(f)
        tm.tile_mappings = {"glow": data["glow"], "overlays": data["overlays"]}
        tm.mood = lambda name: data["moods"][name]
        unexplored = Mock(name="unexplored")
        tm.get_unexplored_tile = Mock(return_value=unexplored)
        ctx = Mock()
        ctx.sdl_window.size = (1280, 800)
        r = GraphicsMapRenderer(tile_manager=tm, context=ctx, settings=settings)
        r._get_tile_dimensions = Mock(return_value=(None, None))
        r._get_sdl_window_dimensions = Mock(return_value=(None, None))
        engine = GameEngine(sound_manager=Mock(), settings=settings)
        engine.game_map.explored_tiles.clear()
        r.render_sprites_layer(engine)
        drawn = [c for c in ctx.sdl_renderer.copy.call_args_list if c.args[0] is unexplored]
        assert drawn, "unexplored, unseen map tiles draw the pattern"
