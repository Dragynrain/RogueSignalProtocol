"""
Log lines never run past the log, and tile textures follow the tile size: a
resize that crosses a whole-number scale step reloads them, and compact art is
chosen from the UI scale, not guessed from the tile size.
"""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from rsp.core.config import GameConfig
from rsp.rendering.tiles import TileManager
from rsp.ui.message_log import MessageLogRenderer


class TestLogWrap:
    @pytest.mark.parametrize("length", [24, 35, 80])
    def test_a_long_word_is_split_to_fit(self, length):
        word = "X" * length
        lines = MessageLogRenderer(settings=None)._wrap_messages([(f"Got {word} ok", (1, 2, 3))])
        width = GameConfig.LOG_WIDTH - 2
        assert all(len(text) <= width for text, _ in lines)
        assert "".join(text.strip() for text, _ in lines).replace(" ", "") == f"Got{word}ok"


def _tile_manager(window, ui_scale="normal"):
    tm = TileManager.__new__(TileManager)
    tm.settings = SimpleNamespace(
        graphics_mode="graphics", get_effective_ui_scale=Mock(return_value=ui_scale)
    )
    tm.texture_cache = {"floor": Mock()}
    tm.ui_scale = "normal"
    tm._get_window_size = Mock(return_value=window)
    tm._calculate_tile_dimensions()
    tm.last_window_size = None
    tm.check_and_handle_resize()  # first call: just records the size
    return tm


class TestResize:
    def test_crossing_a_scale_step_by_a_little_reloads_the_tiles(self):
        base_w, base_h = GameConfig.TILE_SCALE_WINDOW()
        tm = _tile_manager((2 * base_w - 10, 2 * base_h - 10))
        before = tm.tile_width
        tm._get_window_size.return_value = (2 * base_w + 10, 2 * base_h + 10)
        assert tm.check_and_handle_resize() is True
        assert tm.tile_width == 2 * before
        assert tm.texture_cache == {}

    def test_a_big_resize_within_one_step_keeps_the_textures(self):
        base_w, base_h = GameConfig.TILE_SCALE_WINDOW()
        tm = _tile_manager((base_w, base_h))
        tm._get_window_size.return_value = (int(base_w * 1.5), int(base_h * 1.5))
        assert tm.check_and_handle_resize() is False
        assert "floor" in tm.texture_cache


class TestCompactArt:
    @pytest.mark.parametrize("ui_scale,compact", [("compact", True), ("normal", False)])
    def test_compact_art_follows_the_ui_scale_at_any_multiple(self, ui_scale, compact):
        """192 px tiles are compact 48 x 4 as well as normal 64 x 3."""
        tm = TileManager.__new__(TileManager)
        tm.ui_scale = ui_scale
        tm.tile_width = 192
        assert tm._is_compact_size() is compact
