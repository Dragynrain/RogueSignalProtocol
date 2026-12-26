#!/usr/bin/env python3
"""
Integration tests for achievements menu (game_menu_achievements.py).

Tests menu navigation, rendering, scrolling, and interaction with achievement system.
"""

import pytest
import tcod

from rsp.core.config import GameConfig
from rsp.input.actions import InputAction
from rsp.systems.achievements import ALL_ACHIEVEMENTS, AchievementManager
from rsp.ui.menu_achievements import AchievementsMenu
from rsp.ui.screen_utils import ScreenRenderingUtils


class TestAchievementsMenuBasic:
    """Test basic achievements menu functionality."""

    def test_menu_initialization(self):
        """Test menu initializes with correct default state."""
        menu = AchievementsMenu()
        assert menu.scroll_offset == 0
        assert menu.max_visible_lines == 35

    def test_menu_renders_without_crash(self):
        """Test menu renders successfully to console."""
        menu = AchievementsMenu()
        console = tcod.console.Console(GameConfig.SCREEN_WIDTH, GameConfig.SCREEN_HEIGHT)

        # Should not raise any exceptions
        menu.render(console)

    def test_build_achievement_lines_includes_all_categories(self):
        """Test that all achievement categories appear in menu."""
        menu = AchievementsMenu()
        lines = menu._build_achievement_lines()

        # Check for all 6 category headers
        categories = [
            "COMBAT MASTERY",
            "STEALTH MASTERY",
            "EFFICIENCY & SPEED",
            "CHALLENGE RUNS",
            "MASTERY & COLLECTION",
            "LIFETIME",
            "GETTING STARTED",
        ]

        for category in categories:
            assert any(
                category in line["text"] for line in lines
            ), f"Category '{category}' not found in menu"

    def test_build_achievement_lines_includes_all_achievements(self):
        """Every achievement is listed, the early ones included."""
        from rsp.systems.achievements import ALL_ACHIEVEMENTS

        menu = AchievementsMenu()
        lines = menu._build_achievement_lines()

        # Count achievement lines (those with icons like [X], [ ], or [?] for hidden),
        # not category headers, blank lines, or progress lines
        achievement_lines = [
            line
            for line in lines
            if "[X]" in line["text"] or "[ ]" in line["text"] or "[?]" in line["text"]
        ]
        assert len(achievement_lines) == len(
            ALL_ACHIEVEMENTS
        ), f"Expected {len(ALL_ACHIEVEMENTS)} achievements, found {len(achievement_lines)}"

    def test_text_wrapping(self):
        """Test text wrapping works correctly via shared helper."""
        # Short text shouldn't wrap
        short_text = "Short text"
        wrapped = ScreenRenderingUtils.wrap_text(short_text, 50)
        assert wrapped == ["Short text"]

        # Long text should wrap
        long_text = "This is a very long text that definitely needs to be wrapped because it exceeds the maximum width"
        wrapped = ScreenRenderingUtils.wrap_text(long_text, 50)
        assert len(wrapped) > 1
        for line in wrapped:
            assert len(line) <= 50


class TestAchievementsMenuScrolling:
    """Test scrolling functionality."""

    def test_scroll_down_increases_offset(self):
        """Test scrolling down increases offset."""
        menu = AchievementsMenu()
        original_offset = menu.scroll_offset

        # Create KeyDown event for down arrow
        event = tcod.event.KeyDown(
            scancode=0, sym=tcod.event.KeySym.DOWN, mod=tcod.event.Modifier(0), repeat=False
        )

        action = menu.handle_input(event)

        assert action == ""  # Should return empty string (no action)
        assert menu.scroll_offset == original_offset + menu.ARROW_SCROLL_SPEED

    def test_scroll_up_decreases_offset(self):
        """Test scrolling up decreases offset by ARROW_SCROLL_SPEED."""
        menu = AchievementsMenu()
        menu.scroll_offset = 10  # Start at offset 10

        # Create KeyDown event for up arrow
        event = tcod.event.KeyDown(
            scancode=0, sym=tcod.event.KeySym.UP, mod=tcod.event.Modifier(0), repeat=False
        )

        action = menu.handle_input(event)

        assert action == ""
        # Should decrease by ARROW_SCROLL_SPEED (default: 3)
        expected_offset = 10 - menu.ARROW_SCROLL_SPEED
        assert menu.scroll_offset == expected_offset

    def test_scroll_cannot_go_negative(self):
        """Test scrolling up stops at 0."""
        menu = AchievementsMenu()
        menu.scroll_offset = 0

        # Try to scroll up from 0
        event = tcod.event.KeyDown(
            scancode=0, sym=tcod.event.KeySym.UP, mod=tcod.event.Modifier(0), repeat=False
        )

        menu.handle_input(event)

        assert menu.scroll_offset == 0  # Should stay at 0

    def test_scroll_respects_max_bounds(self):
        """Test scrolling down stops at max_scroll."""
        menu = AchievementsMenu()

        # Build lines to get total count
        all_lines = menu._build_achievement_lines()
        max_scroll = max(0, len(all_lines) - menu.max_visible_lines)

        # Set to near max and scroll down
        menu.scroll_offset = max_scroll

        event = tcod.event.KeyDown(
            scancode=0, sym=tcod.event.KeySym.DOWN, mod=tcod.event.Modifier(0), repeat=False
        )

        menu.handle_input(event)

        assert menu.scroll_offset == max_scroll  # Should not exceed max

    def test_mouse_wheel_scrolling(self):
        """Test mouse wheel scrolls the menu."""
        menu = AchievementsMenu()
        menu.render(tcod.console.Console(80, 50))  # render sets the list length used for clamping
        original_offset = menu.scroll_offset

        result = menu.handle_mouse_wheel(tcod.event.MouseWheel(0, -1))

        # Menu handlers return strings, not booleans (empty string = handled, no action)
        assert result == ""
        assert menu.scroll_offset == original_offset + menu.WHEEL_SCROLL_SPEED


class TestAchievementsMenuInput:
    """Test input handling."""

    def test_escape_returns_back(self):
        """Test ESC key returns 'back' action."""
        menu = AchievementsMenu()

        # Create KeyDown event for ESC
        event = tcod.event.KeyDown(
            scancode=0, sym=tcod.event.KeySym.ESCAPE, mod=tcod.event.Modifier(0), repeat=False
        )

        action = menu.handle_input(event)

        assert action == "back"

    def test_mouse_right_click_returns_back(self):
        """Test right-click returns 'back' action (standardized behavior)."""
        menu = AchievementsMenu()

        # Create fake right-click event
        event = type(
            "Event",
            (),
            {
                "button": tcod.event.MouseButton.RIGHT,
                "position": type("Position", (), {"x": 40, "y": 25})(),
            },
        )()

        action = menu.handle_mouse_click(event)

        assert action == "back"

    def test_mouse_left_click_on_empty_space_does_nothing(self):
        """Test left-click on empty space does nothing (removed confusing click-anywhere-to-exit)."""
        menu = AchievementsMenu()

        # Create fake left-click event
        event = type(
            "Event",
            (),
            {
                "button": tcod.event.MouseButton.LEFT,
                "position": type("Position", (), {"x": 40, "y": 25})(),
            },
        )()

        action = menu.handle_mouse_click(event)

        assert action == ""  # Empty string, not "back"

    def test_mouse_motion_returns_empty_string(self):
        """Test mouse motion is ignored (returns empty string, no action)."""
        menu = AchievementsMenu()

        event = type("Event", (), {"position": type("Position", (), {"x": 40, "y": 25})()})()

        result = menu.handle_mouse_motion(event)

        # Menu handlers return strings, not booleans. Empty string = no action.
        assert result == ""


class TestAchievementsMenuIntegration:
    """Test integration with achievement system."""

    def test_menu_displays_unlocked_achievements_correctly(self):
        """Test unlocked achievements show as green with checkmark."""
        # Unlock a test achievement
        AchievementManager._unlocked_achievements = {"first_blood"}

        menu = AchievementsMenu()
        lines = menu._build_achievement_lines()

        # Find the first_blood achievement line
        first_blood_line = None
        for line in lines:
            if "First Blood" in line["text"]:
                first_blood_line = line
                break

        assert first_blood_line is not None
        assert "[X]" in first_blood_line["text"]  # Should have checked checkbox
        # Note: color will be Colors.GREEN tuple, we can't easily test exact color

        # Clean up
        AchievementManager._unlocked_achievements = set()

    def test_menu_displays_locked_achievements_correctly(self):
        """Test locked achievements show as gray with X."""
        # Ensure no achievements unlocked
        AchievementManager._unlocked_achievements = set()

        menu = AchievementsMenu()
        lines = menu._build_achievement_lines()

        # Find any achievement line (e.g., first_blood)
        first_blood_line = None
        for line in lines:
            if "First Blood" in line["text"]:
                first_blood_line = line
                break

        assert first_blood_line is not None
        assert "[ ]" in first_blood_line["text"]  # Should have unchecked checkbox

    def test_menu_shows_progress_count(self):
        """Test menu displays unlock progress in title."""
        # Unlock 3 achievements
        AchievementManager._unlocked_achievements = {"first_blood", "massacre", "overkill"}

        menu = AchievementsMenu()
        console = tcod.console.Console(GameConfig.SCREEN_WIDTH, GameConfig.SCREEN_HEIGHT)

        menu.render(console)

        # Check that title contains progress (rendered to console)
        # We can't easily read back from console, but we can verify the method doesn't crash
        # and that get_unlock_progress returns correct values
        unlocked, total = AchievementManager.get_unlock_progress()
        assert unlocked == 3
        assert total == 47

        # Clean up
        AchievementManager._unlocked_achievements = set()

    def test_hidden_achievements_display_as_locked(self):
        """Test hidden achievements show as '???' when locked."""
        # Ensure no achievements unlocked
        AchievementManager._unlocked_achievements = set()

        # Find a hidden achievement
        hidden_achievement = None
        for achievement in ALL_ACHIEVEMENTS.values():
            if achievement.hidden:
                hidden_achievement = achievement
                break

        if hidden_achievement is None:
            pytest.skip("No hidden achievements defined")

        menu = AchievementsMenu()
        lines = menu._build_achievement_lines()

        # Search for ??? in achievement lines
        has_hidden = any("???" in line["text"] for line in lines)
        assert has_hidden, "Hidden achievements should show as '???'"


class TestAchievementsMenuEdgeCases:
    """Test edge cases and error conditions."""

    def test_menu_handles_no_unlocked_achievements(self):
        """Test menu works when no achievements unlocked."""
        AchievementManager._unlocked_achievements = set()

        menu = AchievementsMenu()
        console = tcod.console.Console(GameConfig.SCREEN_WIDTH, GameConfig.SCREEN_HEIGHT)

        # Should not crash
        menu.render(console)

        # Check progress is 0/47
        unlocked, total = AchievementManager.get_unlock_progress()
        assert unlocked == 0
        assert total == 47

    def test_menu_handles_all_unlocked_achievements(self):
        """Test menu works when all achievements unlocked."""
        # Unlock all achievements
        AchievementManager._unlocked_achievements = set(ALL_ACHIEVEMENTS.keys())

        menu = AchievementsMenu()
        console = tcod.console.Console(GameConfig.SCREEN_WIDTH, GameConfig.SCREEN_HEIGHT)

        # Should not crash
        menu.render(console)

        # Check progress is 47/47
        unlocked, total = AchievementManager.get_unlock_progress()
        assert unlocked == 47
        assert total == 47

        # Clean up
        AchievementManager._unlocked_achievements = set()

    def test_menu_handles_invalid_mouse_wheel_event(self):
        """Test menu handles mouse wheel event without y attribute."""
        menu = AchievementsMenu()

        # Event without 'y' attribute
        event = type("Event", (), {})()

        result = menu.handle_mouse_wheel(event)

        # Menu handlers return strings, not booleans. Empty string = no action.
        assert result == ""

    def test_menu_handles_mouse_click_without_position(self):
        """Test menu handles mouse click event without position."""
        menu = AchievementsMenu()

        # Event without 'position' attribute
        event = type("Event", (), {})()

        action = menu.handle_mouse_click(event)

        assert action == ""


class TestAchievementsMenuActions:
    """Test AchievementsMenu class directly for detailed behavior."""

    def test_scroll_down_increases_offset(self):
        """scroll_down increases scroll offset."""
        menu = AchievementsMenu()
        initial_offset = menu.scroll_offset

        menu.scroll_down()

        assert menu.scroll_offset == initial_offset + menu.ARROW_SCROLL_SPEED

    def test_scroll_up_decreases_offset(self):
        """scroll_up decreases scroll offset."""
        menu = AchievementsMenu()
        menu.scroll_offset = 5  # Set to non-zero

        menu.scroll_up()

        # Should decrease by ARROW_SCROLL_SPEED (3 by default)
        assert menu.scroll_offset == 2

    def test_scroll_up_at_zero_stays_zero(self):
        """scroll_up at offset 0 stays at 0."""
        menu = AchievementsMenu()
        menu.scroll_offset = 0

        menu.scroll_up()

        # Should stay at 0 (clamped)
        assert menu.scroll_offset == 0

    def test_navigate_down_action_scrolls(self):
        """NAVIGATE_DOWN action scrolls down."""
        menu = AchievementsMenu()
        initial_offset = menu.scroll_offset

        result = menu.execute_action(InputAction.NAVIGATE_DOWN)

        # Should scroll down and return "" (stay in menu)
        assert result == ""
        assert menu.scroll_offset == initial_offset + menu.ARROW_SCROLL_SPEED

    def test_navigate_up_action_scrolls(self):
        """NAVIGATE_UP action scrolls up."""
        menu = AchievementsMenu()
        menu.scroll_offset = 5

        result = menu.execute_action(InputAction.NAVIGATE_UP)

        # Should scroll up by ARROW_SCROLL_SPEED (3 by default) and return "" (stay in menu)
        assert result == ""
        assert menu.scroll_offset == 2

    def test_cancel_action_returns_back(self):
        """CANCEL action returns 'back' command."""
        menu = AchievementsMenu()

        result = menu.execute_action(InputAction.CANCEL)

        # Should return 'back' to exit menu
        assert result == "back"

    def test_keyboard_pagedown_scrolls_fast(self):
        """PageDown action scrolls down by PAGE_SCROLL_SPEED lines."""
        menu = AchievementsMenu()
        menu.scroll_offset = 0

        # Execute PAGE_DOWN action directly (keyboard PageDown not mapped)
        result = menu.execute_action(InputAction.NAVIGATE_PAGE_DOWN)

        # Should scroll by PAGE_SCROLL_SPEED (30 lines, less than visible for context)
        assert menu.scroll_offset > 0
        assert result == ""  # Stay in menu

    def test_keyboard_pageup_scrolls_fast(self):
        """PageUp action scrolls up by PAGE_SCROLL_SPEED lines."""
        menu = AchievementsMenu()
        menu.scroll_offset = 50  # Start scrolled down

        # Execute PAGE_UP action directly (keyboard PageUp not mapped)
        result = menu.execute_action(InputAction.NAVIGATE_PAGE_UP)

        # Should scroll up by PAGE_SCROLL_SPEED (30 lines, preserves some context)
        assert menu.scroll_offset == 20  # 50 - 30 = 20
        assert result == ""  # Stay in menu

    def test_mouse_wheel_down_scrolls(self):
        """Mouse wheel down scrolls list down."""
        menu = AchievementsMenu()
        menu.scroll_offset = 0

        # Create mock wheel event (negative y = scroll down)
        result = menu.handle_mouse_wheel(tcod.event.MouseWheel(0, -1))

        # Should scroll down
        assert menu.scroll_offset > 0
        assert result == ""  # Returns empty string

    def test_mouse_wheel_up_scrolls(self):
        """Mouse wheel up scrolls list up."""
        menu = AchievementsMenu()
        menu.scroll_offset = 10

        # Create mock wheel event (positive y = scroll up)
        result = menu.handle_mouse_wheel(tcod.event.MouseWheel(0, 1))

        # Should scroll up
        assert menu.scroll_offset < 10
        assert result == ""  # Returns empty string
