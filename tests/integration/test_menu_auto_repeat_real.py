"""
REAL auto-repeat tests that test the ACTUAL game loop behavior.

These tests simulate the actual polling loop, not just single events.
They would have caught BOTH bugs:
1. D-pad infinite scrolling (no BUTTONUP handling)
2. Left stick no auto-repeat (no polling)

Uses mock_time fixture for deterministic timing (no flaky time.sleep).
"""

import pytest
import tcod
import tcod.event
import tcod.sdl.joystick

from rsp.core.config import GameSettings
from rsp.input.actions import InputContext
from rsp.ui.menu_main import MainMenu


class TestMainMenuAutoRepeatReal:
    """Test ACTUAL auto-repeat behavior in main menu (polling loop simulation)."""

    @pytest.fixture
    def main_menu_with_gamepad(self):
        """Create main menu with gamepad handler."""
        settings = GameSettings()
        settings.master_volume = 0.0
        settings.sfx_volume = 0.0
        settings.music_volume = 0.0

        # Create main menu (background and menus can be None for testing)
        # Settings accessed via singleton (GameSettings() above registers it)
        menu = MainMenu(background=None, menus=None)

        # Ensure gamepad handler exists
        assert hasattr(menu, "gamepad_handler"), "Menu must have gamepad_handler"

        yield menu

    def test_dpad_stops_on_release(self, main_menu_with_gamepad):
        """
        CRITICAL: D-pad auto-repeat must STOP when button is released.

        This test would have FAILED before the fix because MainMenu.handle_input()
        never handled CONTROLLERBUTTONUP events.
        """
        menu = main_menu_with_gamepad

        # Simulate pressing D-pad Down
        down_event = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN",
            which=0,
            button=tcod.sdl.joystick.ControllerButton.DPAD_DOWN,
            pressed=True,
        )
        result = menu.handle_input(down_event)

        # Verify button is tracked as held
        assert (
            menu.gamepad_handler.button_held == tcod.sdl.joystick.ControllerButton.DPAD_DOWN
        ), "After BUTTONDOWN, button_held should be set"

        # NOW: Simulate releasing the button
        up_event = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONUP",
            which=0,
            button=tcod.sdl.joystick.ControllerButton.DPAD_DOWN,
            pressed=False,
        )
        menu.handle_input(up_event)

        # CRITICAL TEST: Verify button state is cleared
        assert menu.gamepad_handler.button_held is None, (
            "After BUTTONUP, button_held MUST be None! "
            "BUG: D-pad scrolls forever because BUTTONUP is not handled!"
        )

        # Verify repeat action is None after release
        context = InputContext.MAIN_MENU
        repeat_action_after_release = menu.gamepad_handler.get_button_repeat_action(context)
        assert (
            repeat_action_after_release is None
        ), "After BUTTONUP, get_button_repeat_action() should return None"

    def test_left_stick_auto_repeat_via_polling(self, main_menu_with_gamepad, mock_time):
        """
        A held left stick keeps moving the selection through the game loop's menu poll.

        The axis event only fires once, so every repeat must come from
        loop._poll_menu_gamepad(), which handle_menu_navigation() calls each frame.
        """
        from rsp.core import loop

        menu = main_menu_with_gamepad
        settings = GameSettings.get_instance()
        count = len(menu.options)
        start = menu.selected_option

        axis_event = tcod.event.ControllerAxis(
            type="CONTROLLERAXISMOTION",
            which=0,
            axis=tcod.sdl.joystick.ControllerAxis.LEFTY,
            value=32767,  # Full down
        )
        menu.handle_input(axis_event)
        assert menu.selected_option == (start + 1) % count, "First analog move is immediate"

        loop._poll_menu_gamepad(menu, settings)
        assert menu.selected_option == (start + 1) % count, "No repeat before the initial delay"

        mock_time.advance(0.45)  # Past the 0.4s initial delay
        loop._poll_menu_gamepad(menu, settings)
        assert menu.selected_option == (start + 2) % count, "Held stick repeats via polling"

        mock_time.advance(0.16)  # Past the 0.15s repeat rate
        loop._poll_menu_gamepad(menu, settings)
        assert menu.selected_option == (start + 3) % count, "Repeat continues while held"

    def test_dpad_and_stick_use_same_timing(self, main_menu_with_gamepad):
        """
        Both D-pad and left stick use similar auto-repeat timing.

        D-pad: 400ms initial delay, 150ms repeat rate
        Stick: 400ms initial delay, 150ms repeat rate
        """
        menu = main_menu_with_gamepad

        # Check D-pad timing constants
        assert (
            menu.gamepad_handler.button_repeat_initial_delay == 0.4
        ), "D-pad initial delay should be 400ms"
        assert menu.gamepad_handler.button_repeat_rate == 0.15, "D-pad repeat rate should be 150ms"

        # Check analog stick timing constants
        assert (
            menu.gamepad_handler.analog_handler.menu_initial_delay == 0.4
        ), "Stick initial delay should be 400ms"
        assert (
            menu.gamepad_handler.analog_handler.menu_repeat_rate == 0.15
        ), "Stick repeat rate should be 150ms"

        # NOTE: Both use the same timing for consistent feel across input methods

    def test_buttonup_clears_state_for_all_dpad_directions(self, main_menu_with_gamepad):
        """
        BUTTONUP must clear button_held state for D-pad navigation directions.

        This prevents the infinite scrolling bug. Main menu only uses UP/DOWN.
        """
        menu = main_menu_with_gamepad
        context = InputContext.MAIN_MENU

        # Test D-pad UP/DOWN (main menu only uses vertical navigation)
        directions = [
            tcod.sdl.joystick.ControllerButton.DPAD_UP,
            tcod.sdl.joystick.ControllerButton.DPAD_DOWN,
        ]

        for direction in directions:
            # Press button
            down_event = tcod.event.ControllerButton(
                type="CONTROLLERBUTTONDOWN", which=0, button=direction, pressed=True
            )
            menu.handle_input(down_event)

            # Verify button is held (only tracked if mapped to a navigation action)
            assert (
                menu.gamepad_handler.button_held == direction
            ), f"Button {direction} should be tracked as held"

            # Release button
            up_event = tcod.event.ControllerButton(
                type="CONTROLLERBUTTONUP", which=0, button=direction, pressed=False
            )
            menu.handle_input(up_event)

            # CRITICAL: Verify state is cleared
            assert menu.gamepad_handler.button_held is None, (
                f"Button {direction} state must be cleared on BUTTONUP! "
                f"Otherwise it scrolls forever!"
            )


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
