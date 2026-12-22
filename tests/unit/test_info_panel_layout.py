"""
Info panel and system log layout: the log starts right under the default info
panel, and a longer hover description grows the panel over the log's top rows
(drawn after the log, with its own bottom border) instead of reserving the
space all the time.
"""

from unittest.mock import Mock, patch

import tcod

from rsp.core.config import GameConfig
from rsp.ui.info_panel import InfoPanelRenderer, InfoProvider


def _info(n):
    return {
        "title": "INFO",
        "lines": [{"text": f"line {i}", "color": (255, 255, 255)} for i in range(n)],
    }


def _render(n_lines):
    console = tcod.console.Console(GameConfig.SCREEN_WIDTH, GameConfig.SCREEN_HEIGHT)
    game = Mock()
    with patch.object(InfoProvider, "get_info_for_hover", return_value=_info(n_lines)):
        InfoPanelRenderer.render(console, game)
    return console


def _row_text(console, y):
    x0 = GameConfig.GAME_AREA_WIDTH()
    return "".join(chr(c) for c in console.ch[y, x0:])


class TestLogStart:
    def test_log_starts_above_the_old_fixed_panel_bottom(self):
        assert 3 <= GameConfig.LOG_START_Y() < GameConfig.INFO_PANEL_HEIGHT

    def test_default_info_fits_above_the_log(self):
        """The default panel (no hover) must not grow over the log header."""
        from rsp.core.config import GameSettings
        from rsp.core.engine import GameEngine

        settings = GameSettings()
        game = GameEngine(sound_manager=Mock(), settings=settings)
        lines = InfoProvider.get_default_info(game)["lines"]
        assert len(lines) + 3 <= GameConfig.LOG_START_Y()


class TestPanelHeight:
    def test_short_content_stops_at_the_log(self):
        console = _render(3)
        y = GameConfig.LOG_START_Y()
        assert "╚" not in _row_text(console, y - 1) and "╚" not in _row_text(console, y)
        assert "line 2" in _row_text(console, 4)

    def test_long_content_grows_the_panel_with_a_bottom_border(self):
        n = GameConfig.INFO_PANEL_HEIGHT - 3
        console = _render(n)
        assert f"line {n - 1}" in _row_text(console, 2 + n - 1)
        bottom = 2 + n
        assert _row_text(console, bottom).startswith("╚")


class TestDrawOrder:
    def test_info_panel_drawn_after_the_log_in_both_modes(self):
        from rsp.rendering.core import GameRenderer

        for graphics in (True, False):
            calls = []
            r = GameRenderer.__new__(GameRenderer)
            r.ui_renderer = Mock()
            r.ui_renderer.render_system_log = Mock(side_effect=lambda *a: calls.append("log"))
            r.ui_renderer.render_info_panel = Mock(side_effect=lambda *a: calls.append("info"))
            r.graphics_renderer = Mock()
            r.glyphs_renderer = Mock()
            r.context = Mock()
            r._is_graphics_mode_available = Mock(return_value=graphics)
            r._render_dialogue_and_popups = Mock()
            console = tcod.console.Console(GameConfig.SCREEN_WIDTH, GameConfig.SCREEN_HEIGHT)
            r._render_main_game_screen(console, Mock())
            assert calls.index("log") < calls.index("info"), f"graphics={graphics}"
