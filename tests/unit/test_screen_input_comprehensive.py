#!/usr/bin/env python3
"""
Comprehensive input tests for all menu screens.

Tests that each screen properly handles:
- Keyboard input (arrow keys, Enter, ESC)
- Gamepad D-pad (via button events)
- Left analog stick (via axis events)
- Mouse clicks (where applicable)

TDD: These tests define expected behavior. Failures indicate missing input support.
"""

from unittest.mock import patch

import pytest
import tcod.console
import tcod.event
import tcod.sdl.joystick

# =============================================================================
# Test Fixtures
# =============================================================================


@pytest.fixture
def settings():
    """Create GameSettings with gamepad enabled and ascension reset."""
    from rsp.core.config import GameSettings

    s = GameSettings()
    s.gamepad_enabled = True
    s.gamepad_deadzone = 0.15
    s.gamepad_direction_locking = True
    # Reset ascension to defaults to ensure consistent menu options
    s.ascension = {"current_level": 0, "highest_unlocked": 0, "victories_per_level": {}}
    return s


@pytest.fixture
def input_mapper():
    """Create InputMapper with default bindings."""
    from rsp.input.mappings import InputMapper

    return InputMapper()


@pytest.fixture
def console():
    """Create console for rendering tests."""
    return tcod.console.Console(80, 50)


def make_key_event(sym):
    """Create a real KeyDown event."""
    return tcod.event.KeyDown(scancode=0, sym=sym, mod=tcod.event.Modifier.NONE)


def make_button_event(button, pressed=True):
    """Create a real ControllerButton event."""
    event_type = "CONTROLLERBUTTONDOWN" if pressed else "CONTROLLERBUTTONUP"
    return tcod.event.ControllerButton(type=event_type, which=0, button=button, pressed=pressed)


def make_axis_event(axis, value):
    """Create a real ControllerAxis event."""
    return tcod.event.ControllerAxis(type="CONTROLLERAXISMOTION", which=0, axis=axis, value=value)


# =============================================================================
# Main Menu Input Tests
# =============================================================================


class TestMainMenuInputSupport:
    """Test MainMenu handles all input types."""

    def test_keyboard_confirm(self, settings):
        """MainMenu responds to Enter key."""
        from rsp.systems.save import SaveGameManager
        from rsp.ui.menu_main import MainMenu

        with patch.object(SaveGameManager, "save_exists", return_value=False):
            menu = MainMenu()
            menu.selected_option = 1  # Tutorial (New, Tutorial, Settings, ...)

            result = menu.handle_input(make_key_event(tcod.event.KeySym.RETURN))
            assert result == "tutorial"

    def test_gamepad_confirm(self, settings):
        """MainMenu responds to A button."""
        from rsp.systems.save import SaveGameManager
        from rsp.ui.menu_main import MainMenu

        with patch.object(SaveGameManager, "save_exists", return_value=False):
            menu = MainMenu()
            menu.selected_option = 1  # Tutorial (New, Tutorial, Settings, ...)

            result = menu.handle_input(make_button_event(tcod.sdl.joystick.ControllerButton.A))
            assert result == "tutorial"


# =============================================================================
# Controls Hub Input Tests
# =============================================================================


class TestControlsMenuHubInputSupport:
    """Test ControlsMenuHub handles all input types."""

    def test_keyboard_navigation(self, settings):
        """ControlsMenuHub responds to arrow keys."""
        from rsp.ui.menu_controls import ControlsMenuHub

        menu = ControlsMenuHub(settings, None)
        initial = menu.selected_option

        menu.handle_input(make_key_event(tcod.event.KeySym.DOWN))
        assert menu.selected_option == initial + 1

    def test_dpad_navigation(self, settings):
        """ControlsMenuHub responds to D-pad."""
        from rsp.ui.menu_controls import ControlsMenuHub

        menu = ControlsMenuHub(settings, None)
        initial = menu.selected_option

        menu.handle_input(make_button_event(tcod.sdl.joystick.ControllerButton.DPAD_DOWN))
        assert menu.selected_option == initial + 1

    def test_keyboard_confirm(self, settings):
        """ControlsMenuHub responds to Enter."""
        from rsp.ui.menu_controls import ControlsMenuHub

        menu = ControlsMenuHub(settings, None)
        menu.selected_option = 0  # Keyboard Bindings

        result = menu.handle_input(make_key_event(tcod.event.KeySym.RETURN))
        assert result == "keyboard_bindings"

    def test_gamepad_confirm(self, settings):
        """ControlsMenuHub responds to A button."""
        from rsp.ui.menu_controls import ControlsMenuHub

        menu = ControlsMenuHub(settings, None)
        menu.selected_option = 0

        result = menu.handle_input(make_button_event(tcod.sdl.joystick.ControllerButton.A))
        assert result == "keyboard_bindings"


# =============================================================================
# Gamepad Settings Menu Input Tests
# =============================================================================


class TestGamepadSettingsMenuInputSupport:
    """Test GamepadSettingsMenu handles all input types including horizontal."""

    def test_keyboard_navigation(self, settings):
        """GamepadSettingsMenu responds to arrow keys."""
        from rsp.ui.menu_controls import GamepadSettingsMenu

        menu = GamepadSettingsMenu(settings, None)
        initial = menu.selected_option

        menu.handle_input(make_key_event(tcod.event.KeySym.DOWN))
        assert menu.selected_option == initial + 1

    def test_dpad_navigation(self, settings):
        """GamepadSettingsMenu responds to D-pad."""
        from rsp.ui.menu_controls import GamepadSettingsMenu

        menu = GamepadSettingsMenu(settings, None)
        initial = menu.selected_option

        menu.handle_input(make_button_event(tcod.sdl.joystick.ControllerButton.DPAD_DOWN))
        assert menu.selected_option == initial + 1

    def test_keyboard_horizontal_adjusts_deadzone(self, settings):
        """Left/Right arrows adjust deadzone slider."""
        from rsp.ui.menu_controls import GamepadSettingsMenu

        menu = GamepadSettingsMenu(settings, None)
        menu.selected_option = 1  # Stick Deadzone

        original = settings.gamepad_deadzone
        menu.handle_input(make_key_event(tcod.event.KeySym.RIGHT))
        assert settings.gamepad_deadzone > original

    def test_dpad_horizontal_adjusts_deadzone(self, settings):
        """D-pad left/right adjust deadzone slider."""
        from rsp.ui.menu_controls import GamepadSettingsMenu

        menu = GamepadSettingsMenu(settings, None)
        menu.selected_option = 1  # Stick Deadzone

        original = settings.gamepad_deadzone
        menu.handle_input(make_button_event(tcod.sdl.joystick.ControllerButton.DPAD_RIGHT))
        assert settings.gamepad_deadzone > original


# =============================================================================
# Achievements Menu Input Tests
# =============================================================================


class TestAchievementsMenuInputSupport:
    """Test AchievementsMenu handles all input types."""

    def test_keyboard_navigation(self, settings):
        """AchievementsMenu responds to arrow keys."""
        from rsp.ui.menu_achievements import AchievementsMenu

        menu = AchievementsMenu()
        menu.render(tcod.console.Console(80, 50))  # rendered once before input arrives

        # PageDown maps to MOVE_SOUTHEAST globally; this screen turns it into a page scroll
        menu.handle_input(make_key_event(tcod.event.KeySym.PAGEDOWN))
        assert menu.scroll_offset == menu.PAGE_SCROLL_SPEED

    def test_dpad_navigation(self, settings):
        """AchievementsMenu responds to D-pad."""
        from rsp.ui.menu_achievements import AchievementsMenu

        menu = AchievementsMenu()
        initial_offset = menu.scroll_offset

        # D-pad down should scroll down
        menu.handle_input(make_button_event(tcod.sdl.joystick.ControllerButton.DPAD_DOWN))

        # The achievements list is longer than one screen, so this scrolls by one step
        assert initial_offset == 0
        assert menu.scroll_offset == menu.ARROW_SCROLL_SPEED

    def test_gamepad_cancel(self, settings):
        """AchievementsMenu responds to B button."""
        from rsp.ui.menu_achievements import AchievementsMenu

        menu = AchievementsMenu()

        result = menu.handle_input(make_button_event(tcod.sdl.joystick.ControllerButton.B))
        assert result == "back"
