"""
Enemy state markers in graphics mode: a small "?", "!" or pause badge, so alert
state reads by shape and not by the halo's colour alone.
"""

from unittest.mock import Mock

import numpy as np
import pytest

from rsp.core.config import GameSettings
from rsp.entities.base import EnemyState
from rsp.rendering.state_markers import MARKER_KINDS, marker_kind, marker_pixels, marker_rect
from rsp.rendering.tiles import TileManager


class TestMarkerKind:
    def test_unaware_has_none(self):
        assert marker_kind(EnemyState.UNAWARE, 0) is None

    def test_states(self):
        assert marker_kind(EnemyState.ALERT, 0) == "alert"
        assert marker_kind(EnemyState.HOSTILE, 0) == "hostile"

    def test_disabled_wins(self):
        assert marker_kind(EnemyState.HOSTILE, 1) == "disabled"


class TestMarkerPixels:
    def test_shapes_differ_without_colour(self):
        glyphs = [
            np.all(marker_pixels(k, 3, (200, 0, 0))[..., :3] == 255, axis=-1) for k in MARKER_KINDS
        ]
        assert all(g.any() for g in glyphs)
        for i, a in enumerate(glyphs):
            for b in glyphs[i + 1 :]:
                assert not np.array_equal(a, b)

    def test_border_takes_the_state_colour(self):
        px = marker_pixels("hostile", 2, (220, 20, 60))
        assert tuple(px[0, 0]) == (220, 20, 60, 255)


class TestMarkerSize:
    @pytest.mark.parametrize("size", [64, 48])
    def test_texture_is_drawn_one_to_one(self, size):
        settings = GameSettings()
        settings.graphics_mode = "graphics"
        settings.ui_scale = "normal" if size == 64 else "compact"
        ctx = Mock()
        ctx.sdl_window = None
        uploads = []
        ctx.sdl_renderer.upload_texture = lambda px: uploads.append(px) or Mock()
        tm = TileManager(ctx, settings)
        uploads.clear()
        tex = tm.get_state_marker("alert")
        assert tm.get_state_marker("alert") is tex, "built once"
        scale = tm.tile_mappings["overlays"]["state_markers"]["scale"]
        x, y, w, h = marker_rect((0, 0, tm.tile_width, tm.tile_height), scale)
        assert uploads[0].shape[:2] == (h, w)
        assert x + w == tm.tile_width and y == 0, "top right corner"


def test_help_page_explains_every_badge():
    from rsp.ui.menu_help_graphics import GraphicalHelpMenu

    menu = GraphicalHelpMenu(Mock(), Mock())
    text = [line[2] for line in menu._build_map_page()["text_lines"]]
    for badge, state in (("?", "Alert"), ("!", "Hostile"), ("||", "Disabled")):
        assert any(t.startswith(badge) and state in t for t in text), state
