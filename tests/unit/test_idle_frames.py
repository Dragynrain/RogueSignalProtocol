"""
Idle animation in graphics mode: the player and the Admin cycle through a few
frames, each sprite out of step by its map position.
"""

import json
import os
from unittest.mock import Mock

from rsp.core.config import GameSettings
from rsp.rendering.sprite_glow import frame_index
from rsp.rendering.tiles import TileManager


class TestFrameIndex:
    def test_cycles_through_all_frames(self):
        seen = {frame_index(t / 10, 4, fps=2.5, x=0, y=0) for t in range(40)}
        assert seen == {0, 1, 2, 3}

    def test_holds_a_frame_for_one_over_fps(self):
        assert frame_index(0.0, 4, fps=2.0, x=0, y=0) == frame_index(0.49, 4, fps=2.0, x=0, y=0)

    def test_position_shifts_the_phase(self):
        frames = {frame_index(0.0, 4, fps=2.0, x=x, y=3) for x in range(20)}
        assert len(frames) > 1

    def test_single_frame_is_always_zero(self):
        assert frame_index(12.3, 1, fps=2.0, x=5, y=5) == 0


def _config():
    with open("graphics_tiles.json", encoding="utf-8") as f:
        return json.load(f)


class TestFrameConfig:
    def test_player_and_admin_have_frames_on_disk(self):
        cfg = _config()
        for entry in (cfg["player"], cfg["enemies"]["Admin Avatar"]):
            assert len(entry["frames"]) == len(entry["frames_compact"]) >= 2
            assert entry["frame_fps"] > 0
            for f in entry["frames"] + entry["frames_compact"]:
                assert os.path.exists(os.path.join("graphics", f)), f


class TestTileManagerFrames:
    @staticmethod
    def _manager():
        ctx = Mock()
        ctx.sdl_renderer = Mock()
        ctx.sdl_window = None
        settings = GameSettings()
        settings.graphics_mode = "graphics"
        settings.ui_scale = "normal"
        return TileManager(ctx, settings)

    def test_animated_tile_uploads_each_frame_once(self):
        tm = self._manager()
        tm._upload = Mock(side_effect=lambda px: Mock())
        textures = {id(tm.get_animated_tile("player", t / 4, 0, 0)) for t in range(40)}
        assert len(textures) == len(_config()["player"]["frames"])
        assert tm._upload.call_count == len(_config()["player"]["frames"])

    def test_unanimated_sprite_falls_back_to_its_tile(self):
        tm = self._manager()
        tm.get_tile = Mock(return_value="static")
        assert tm.get_animated_tile("Hunter", 1.0, 0, 0) == "static"


class TestRendererUsesFrames:
    def test_player_drawn_from_its_idle_frames(self):
        from rsp.core.engine import GameEngine
        from rsp.rendering.graphics import GraphicsMapRenderer

        settings = GameSettings()
        settings.graphics_mode = "graphics"
        cfg = _config()
        tm = Mock()
        tm.tile_width = tm.tile_height = 32
        tm.glow_margin = Mock(return_value=8)
        tm.tile_mappings = {"glow": cfg["glow"], "overlays": cfg["overlays"]}
        tm.mood = lambda name: cfg["moods"][name]
        frame = Mock(name="player frame")
        tm.get_animated_tile = Mock(side_effect=lambda name, t, x, y: frame if name == "player" else Mock())
        ctx = Mock()
        ctx.sdl_window.size = (1280, 800)
        r = GraphicsMapRenderer(tile_manager=tm, context=ctx, settings=settings)
        r._get_tile_dimensions = Mock(return_value=(None, None))
        r._get_sdl_window_dimensions = Mock(return_value=(None, None))
        engine = GameEngine(sound_manager=Mock(), settings=settings)
        r.render_sprites_layer(engine)
        assert any(c.args[0] is frame for c in ctx.sdl_renderer.copy.call_args_list)
