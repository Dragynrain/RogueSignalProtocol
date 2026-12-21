"""
Test achievements pagination logic.

Regression test for incorrect page number display when at max scroll.
"""

import tcod.console
import tcod.event

from rsp.core.config import GameConfig
from rsp.ui.menu_achievements import AchievementsMenu


def _menu_with_lines(n):
    menu = AchievementsMenu()
    menu._build_achievement_lines = lambda: [
        {"x": 0, "text": f"Line {i}", "color": (255, 255, 255)} for i in range(n)
    ]
    return menu


def _key(sym):
    return tcod.event.KeyDown(scancode=0, sym=sym, mod=tcod.event.Modifier.NONE)


def _footer_text(menu):
    console = tcod.console.Console(GameConfig.SCREEN_WIDTH, GameConfig.SCREEN_HEIGHT)
    menu.render(console)
    return "".join(chr(c) for c in console.ch[GameConfig.SCREEN_HEIGHT - 4, :])


class TestAchievementsPagination:
    """Test achievements screen pagination calculations."""

    def test_page_indicator_at_start(self):
        """At scroll offset 0, the rendered footer reads page 1 of 3."""
        menu = _menu_with_lines(100)
        assert "Page 1/3" in _footer_text(menu)

    def test_page_indicator_at_max_scroll(self):
        """At max scroll the footer shows the last page (regression: it showed 2/3)."""
        menu = _menu_with_lines(100)
        menu.scroll_offset = 100 - menu.max_visible_lines
        assert "Page 3/3" in _footer_text(menu)

    def test_end_key_scrolls_to_bottom(self):
        """End (MOVE_SOUTHWEST in this context) jumps to the last full page."""
        menu = _menu_with_lines(100)
        menu.handle_input(_key(tcod.event.KeySym.END))
        assert menu.scroll_offset == 100 - menu.max_visible_lines

    def test_home_key_scrolls_to_top(self):
        """Home (MOVE_NORTHWEST in this context) jumps back to offset 0."""
        menu = _menu_with_lines(100)
        menu.scroll_offset = 40
        menu.handle_input(_key(tcod.event.KeySym.HOME))
        assert menu.scroll_offset == 0

    def test_page_down_key_scrolls_one_page(self):
        """The PageDown key (MOVE_SOUTHEAST globally) pages the list here."""
        menu = _menu_with_lines(100)
        _footer_text(menu)  # the screen is rendered once before any input arrives
        menu.handle_input(_key(tcod.event.KeySym.PAGEDOWN))
        assert menu.scroll_offset == menu.PAGE_SCROLL_SPEED

    def test_page_up_key_scrolls_one_page_back(self):
        menu = _menu_with_lines(100)
        menu.scroll_offset = 50
        menu.handle_input(_key(tcod.event.KeySym.PAGEUP))
        assert menu.scroll_offset == 50 - menu.PAGE_SCROLL_SPEED

    def test_page_scroll_speed_preserves_context(self):
        """PAGE_SCROLL_SPEED should be less than max_visible_lines to preserve context."""
        menu = AchievementsMenu()

        # Should scroll less than a full page to avoid splitting achievements
        # and to keep some context visible when paging through
        assert (
            menu.PAGE_SCROLL_SPEED < menu.max_visible_lines
        ), f"PAGE_SCROLL_SPEED ({menu.PAGE_SCROLL_SPEED}) should be less than max_visible_lines ({menu.max_visible_lines})"
        assert (
            menu.PAGE_SCROLL_SPEED >= menu.max_visible_lines - 10
        ), "PAGE_SCROLL_SPEED should still be close to full page for efficient navigation"

    def test_page_down_moves_by_page_scroll_speed(self):
        """Pressing Page Down should advance by PAGE_SCROLL_SPEED lines."""
        menu = AchievementsMenu()
        menu._build_achievement_lines = lambda: [
            {"x": 0, "text": f"Line {i}", "color": (255, 255, 255)} for i in range(100)
        ]

        initial_offset = 0
        menu.scroll_offset = initial_offset

        # Execute page down action
        from rsp.input.actions import InputAction

        menu.execute_action(InputAction.NAVIGATE_PAGE_DOWN)

        # Should have moved by PAGE_SCROLL_SPEED (preserves context for split prevention)
        expected_offset = initial_offset + menu.PAGE_SCROLL_SPEED
        assert (
            menu.scroll_offset == expected_offset
        ), f"Page down should move {menu.PAGE_SCROLL_SPEED} lines, moved {menu.scroll_offset - initial_offset}"
