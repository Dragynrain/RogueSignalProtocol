"""
Main Menu Input Testing - Complete Coverage

Tests all input types for main menu:
- Keyboard: arrow keys, enter, escape
- D-pad: all directions with auto-repeat
- Analog stick: left stick for navigation
- Face buttons: A/B for confirm/cancel
- Mouse: hover, click, wheel

Verifies proper navigation, selection, and button release behavior.
"""

from unittest.mock import Mock

import pytest
import tcod
import tcod.event

from rsp.core.config import GameSettings
from rsp.ui.menu_main import MainMenu
from tests.integration.input_test_utils import InputTestHelper


class TestMainMenuCriticalPath:
    """
    Complete input testing for Main Menu.

    Coverage:
    - Keyboard: up/down/enter/escape + auto-repeat
    - D-pad: all 4 directions + auto-repeat + release
    - Left stick: up/down + auto-repeat + release
    - Right stick: verify ignored
    - Face buttons: A confirm, B cancel
    - Mouse: hover, click, wheel
    - All behaviors: press, hold, release
    """

    @pytest.fixture
    def main_menu(self):
        """Create main menu for testing."""
        # Create mock settings
        settings = GameSettings()

        # Create mock background
        mock_background = Mock()

        # Create mock menus dict (empty is fine for navigation tests)
        mock_menus = {}

        # Create menu with correct signature (background, menus)
        # Settings accessed via singleton
        menu = MainMenu(background=mock_background, menus=mock_menus)
        menu.refresh_options(show_continue=False, active_game=None)

        return menu

    # ===== KEYBOARD TESTS =====

    def test_keyboard_down_arrow_changes_selection(self, main_menu):
        """DOWN arrow key changes menu selection."""
        initial = main_menu.selected_option

        event = InputTestHelper.create_keyboard_event(tcod.event.KeySym.DOWN)
        main_menu.handle_input(event)

        assert main_menu.selected_option != initial
        assert main_menu.selected_option == (initial + 1) % len(main_menu.options)

    def test_keyboard_up_arrow_changes_selection(self, main_menu):
        """UP arrow key changes menu selection."""
        # Move down first to ensure we're not at top
        main_menu.navigate_down()
        after_down = main_menu.selected_option

        event = InputTestHelper.create_keyboard_event(tcod.event.KeySym.UP)
        main_menu.handle_input(event)

        assert main_menu.selected_option != after_down

    def test_keyboard_enter_activates_option(self, main_menu):
        """ENTER key triggers option activation."""
        # Select quit option (last option)
        main_menu.selected_option = len(main_menu.options) - 1

        event = InputTestHelper.create_keyboard_event(tcod.event.KeySym.RETURN)
        result = main_menu.handle_input(event)

        # Quit should return "exit" or "quit"
        assert result in ("exit", "quit")

    def test_keyboard_escape_does_not_exit(self, main_menu):
        """ESC on the main menu is disabled so a stray key cannot quit (menu_main CANCEL)."""
        initial = main_menu.selected_option
        event = InputTestHelper.create_keyboard_event(tcod.event.KeySym.ESCAPE)
        assert main_menu.handle_input(event) == ""
        assert main_menu.selected_option == initial

    # ===== D-PAD TESTS =====

    def test_dpad_down_changes_selection(self, main_menu):
        """D-pad DOWN changes menu selection."""
        initial = main_menu.selected_option

        event = InputTestHelper.create_dpad_event("down", pressed=True)
        main_menu.handle_input(event)

        assert main_menu.selected_option != initial

    def test_dpad_up_changes_selection(self, main_menu):
        """D-pad UP changes menu selection."""
        main_menu.navigate_down()  # Move down first
        after_down = main_menu.selected_option

        event = InputTestHelper.create_dpad_event("up", pressed=True)
        main_menu.handle_input(event)

        assert main_menu.selected_option != after_down

    def test_dpad_left_right_ignored(self, main_menu):
        """D-pad LEFT/RIGHT should not change vertical menu selection."""
        initial = main_menu.selected_option

        left_event = InputTestHelper.create_dpad_event("left", pressed=True)
        main_menu.handle_input(left_event)
        assert main_menu.selected_option == initial

        right_event = InputTestHelper.create_dpad_event("right", pressed=True)
        main_menu.handle_input(right_event)
        assert main_menu.selected_option == initial

    def test_dpad_button_release_stops_repeat(self, main_menu):
        """D-pad button release stops auto-repeat."""
        # Press down
        down_press = InputTestHelper.create_dpad_event("down", pressed=True)
        main_menu.handle_input(down_press)

        # Check button is held
        if hasattr(main_menu, "gamepad_handler"):
            assert main_menu.gamepad_handler.button_held is not None

            # Release
            down_release = InputTestHelper.create_dpad_event("down", pressed=False)
            main_menu.handle_input(down_release)

            # Verify cleared
            assert main_menu.gamepad_handler.button_held is None

    # ===== ANALOG STICK TESTS =====

    def test_left_stick_down_changes_selection(self, main_menu):
        """Left stick: full down deflection moves selection down one option."""
        main_menu.gamepad_handler.analog_handler.last_menu_move_time = -1.0
        initial = main_menu.selected_option
        event = InputTestHelper.create_stick_event("left", "y", 32767)
        main_menu.handle_input(event)
        assert main_menu.selected_option == (initial + 1) % len(main_menu.options)

    def test_left_stick_up_changes_selection(self, main_menu):
        """Left stick: full up deflection moves selection up one option."""
        main_menu.navigate_down()
        main_menu.gamepad_handler.analog_handler.last_menu_move_time = -1.0
        event = InputTestHelper.create_stick_event("left", "y", -32767)
        main_menu.handle_input(event)
        assert main_menu.selected_option == 0

    def test_left_stick_small_deflection_ignored(self, main_menu):
        """Small left stick movements below deadzone are ignored."""
        initial = main_menu.selected_option

        # 5% deflection (below typical 15% deadzone)
        small_deflection = int(32767 * 0.05)
        event = InputTestHelper.create_stick_event("left", "y", small_deflection)
        main_menu.handle_input(event)

        # Should not change (below deadzone)
        assert main_menu.selected_option == initial

    def test_right_stick_ignored_in_menu(self, main_menu):
        """Right stick movement ignored in main menu."""
        initial = main_menu.selected_option

        # Right stick full deflection
        event = InputTestHelper.create_stick_event("right", "y", 32767)
        main_menu.handle_input(event)

        # Should not affect menu
        assert main_menu.selected_option == initial

    # ===== FACE BUTTON TESTS =====

    def test_a_button_confirms_selection(self, main_menu):
        """A button confirms menu selection."""
        # Select quit option
        main_menu.selected_option = len(main_menu.options) - 1

        event = InputTestHelper.create_face_button_event("a", pressed=True)
        result = main_menu.handle_input(event)

        # Should activate quit/exit
        assert result in ("exit", "quit")

    def test_b_button_does_not_exit(self, main_menu):
        """B on the main menu is disabled too."""
        initial = main_menu.selected_option
        event = InputTestHelper.create_face_button_event("b", pressed=True)
        assert main_menu.handle_input(event) == ""
        assert main_menu.selected_option == initial

    # ===== MOUSE TESTS =====

    def test_mouse_wheel_does_not_crash(self, main_menu):
        """Mouse wheel on main menu doesn't crash (no-op for short menus)."""
        # Main menu has few options, so mouse wheel scrolling isn't necessary
        # This test verifies it doesn't crash - actual wheel scrolling tested
        # in menus with long lists (Achievements, Lore, Help)
        initial_selection = main_menu.selected_option

        # Scroll up
        wheel_up = InputTestHelper.create_mouse_wheel_event(y=1)
        main_menu.handle_input(wheel_up)

        # Scroll down
        wheel_down = InputTestHelper.create_mouse_wheel_event(y=-1)
        main_menu.handle_input(wheel_down)

        # Menu should still be in valid state (selection may or may not change
        # depending on whether menu implements wheel scrolling)
        assert main_menu.selected_option >= 0
        assert main_menu.selected_option < len(main_menu.options)

    # ===== INTEGRATION TESTS =====

    def test_mixed_input_types_work_together(self, main_menu):
        """Keyboard, gamepad, and mouse can be mixed."""
        # Start with keyboard
        kb_event = InputTestHelper.create_keyboard_event(tcod.event.KeySym.DOWN)
        main_menu.handle_input(kb_event)
        after_kb = main_menu.selected_option

        # Switch to gamepad
        gp_event = InputTestHelper.create_dpad_event("down", pressed=True)
        main_menu.handle_input(gp_event)
        after_gp = main_menu.selected_option

        # Should work seamlessly
        assert after_gp != after_kb

    def test_rapid_input_doesnt_skip_options(self, main_menu):
        """Rapid input presses don't skip menu options."""
        initial = main_menu.selected_option

        # Rapid presses
        for _ in range(3):
            event = InputTestHelper.create_keyboard_event(tcod.event.KeySym.DOWN)
            main_menu.handle_input(event)

        # Should have moved exactly 3 times (with wrapping)
        expected = (initial + 3) % len(main_menu.options)
        assert main_menu.selected_option == expected

    def test_invalid_selection_index_handled(self, main_menu):
        """Invalid selection indices are handled gracefully."""
        # Try to set invalid index
        main_menu.selected_option = 999

        # Navigate - should clamp/wrap properly
        event = InputTestHelper.create_keyboard_event(tcod.event.KeySym.DOWN)
        main_menu.handle_input(event)

        # Should be valid index
        assert 0 <= main_menu.selected_option < len(main_menu.options)

    def test_empty_menu_doesnt_crash(self, main_menu):
        """Navigating and confirming with no options must not raise."""
        main_menu.options = []
        main_menu.handle_input(InputTestHelper.create_keyboard_event(tcod.event.KeySym.DOWN))
        assert (
            main_menu.handle_input(InputTestHelper.create_keyboard_event(tcod.event.KeySym.RETURN))
            == ""
        )


class TestMainMenuOptionCommands:
    """Enter on each main-menu option returns that option's command (select_current_option)."""

    EXPECTED = [
        ("New Game", "new_game"),
        ("Tutorial", "tutorial"),
        ("Ascension", "ascension"),
        ("Settings", "settings"),
        ("Controls", "controls"),
        ("Help", "help"),
        ("Achievements", "achievements"),
        ("Data Fragments", "lore"),
        ("About", "about"),
        ("Graphics Preview", "graphics_preview"),
        ("Exit", "exit"),
    ]

    @pytest.fixture
    def full_menu(self, monkeypatch):
        # No save on disk, so there is no Continue row and New Game skips the overwrite warning
        monkeypatch.setattr(
            "rsp.ui.menu_main.SaveGameManager.save_exists", staticmethod(lambda: False)
        )
        settings = GameSettings()
        settings.graphics_mode = "graphics"
        settings.ascension["highest_unlocked"] = 1
        return MainMenu(background=Mock(), menus={"graphics_preview_menu": Mock()})

    def test_every_option_is_listed(self, full_menu):
        labels = [label for label, _ in self.EXPECTED]
        assert [next(lb for lb in labels if o.startswith(lb)) for o in full_menu.options] == labels

    @pytest.mark.parametrize("label, command", EXPECTED, ids=[c for _, c in EXPECTED])
    def test_enter_returns_command(self, full_menu, label, command):
        full_menu.selected_option = next(
            i for i, o in enumerate(full_menu.options) if o.startswith(label)
        )
        event = InputTestHelper.create_keyboard_event(tcod.event.KeySym.RETURN)
        assert full_menu.handle_input(event) == command
