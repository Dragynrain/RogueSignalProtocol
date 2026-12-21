"""
Comprehensive tests for gamepad input mappings across ALL menu contexts.

Prevents regressions like:
- Missing D-pad left/right in contexts that need horizontal navigation
- Missing analog stick horizontal support in contexts that need it
- Inconsistent input mappings between similar menus

This test suite should ALWAYS pass and catch configuration mistakes early.
"""

import pytest
import tcod.event
import tcod.sdl.joystick

from rsp.input.actions import InputAction, InputContext
from rsp.input.mappings import InputMapper


class TestMenuGamepadInputCompleteness:
    """Verify all menu contexts have complete and correct gamepad mappings."""

    @pytest.fixture
    def mapper(self):
        """Input mapper for testing."""
        return InputMapper()

    def test_all_menu_contexts_have_basic_buttons(self, mapper):
        """
        All menu contexts must have A (confirm) and B (cancel/back) buttons mapped.

        This is the minimum viable input for any menu screen.
        """
        menu_contexts = [
            InputContext.MAIN_MENU,
            InputContext.SETTINGS_MENU,
            InputContext.HELP,
            InputContext.LORE_VIEWER,
            InputContext.ACHIEVEMENTS_SCREEN,
            InputContext.GRAPHICS_PREVIEW,
            InputContext.ABOUT_MENU,
            InputContext.CONTROLS_MENU,
        ]

        failures = []

        for context in menu_contexts:
            # Test A button (confirm)
            action_a = mapper.get_action_for_gamepad_button(
                tcod.sdl.joystick.ControllerButton.A, context
            )
            if action_a != InputAction.CONFIRM:
                failures.append(f"{context.name}: A button not mapped to CONFIRM")

            # Test B button (cancel/back)
            action_b = mapper.get_action_for_gamepad_button(
                tcod.sdl.joystick.ControllerButton.B, context
            )
            if action_b != InputAction.CANCEL:
                failures.append(f"{context.name}: B button not mapped to CANCEL")

        if failures:
            pytest.fail(
                "Missing basic button mappings:\n" + "\n".join(f"  - {f}" for f in failures)
            )

    def test_all_menu_contexts_have_vertical_navigation(self, mapper):
        """
        All menu contexts must have D-pad UP/DOWN for vertical navigation.

        Even menus with horizontal features still need vertical scrolling.
        """
        menu_contexts = [
            InputContext.MAIN_MENU,
            InputContext.SETTINGS_MENU,
            InputContext.HELP,
            InputContext.LORE_VIEWER,
            InputContext.ACHIEVEMENTS_SCREEN,
            InputContext.GRAPHICS_PREVIEW,
            InputContext.ABOUT_MENU,
            InputContext.CONTROLS_MENU,
        ]

        failures = []

        for context in menu_contexts:
            # Test D-pad UP
            action_up = mapper.get_action_for_gamepad_button(
                tcod.sdl.joystick.ControllerButton.DPAD_UP, context
            )
            if action_up != InputAction.NAVIGATE_UP:
                failures.append(f"{context.name}: D-pad UP not mapped to NAVIGATE_UP")

            # Test D-pad DOWN
            action_down = mapper.get_action_for_gamepad_button(
                tcod.sdl.joystick.ControllerButton.DPAD_DOWN, context
            )
            if action_down != InputAction.NAVIGATE_DOWN:
                failures.append(f"{context.name}: D-pad DOWN not mapped to NAVIGATE_DOWN")

        if failures:
            pytest.fail("Missing vertical navigation:\n" + "\n".join(f"  - {f}" for f in failures))

    def test_vertical_only_menus_dont_have_horizontal(self, mapper):
        """
        Contexts that are PURELY vertical should NOT have D-pad LEFT/RIGHT.

        This ensures we're not accidentally mapping unnecessary inputs,
        which could cause confusion or conflicts.
        """
        vertical_only_contexts = [
            (InputContext.MAIN_MENU, "Main Menu"),
            # Note: ABOUT_MENU and INVENTORY are in a gray area - they might get
            # horizontal features later. For now, we just verify the ones we're
            # absolutely sure are vertical-only.
        ]

        for context, description in vertical_only_contexts:
            action_left = mapper.get_action_for_gamepad_button(
                tcod.sdl.joystick.ControllerButton.DPAD_LEFT, context
            )
            action_right = mapper.get_action_for_gamepad_button(
                tcod.sdl.joystick.ControllerButton.DPAD_RIGHT, context
            )

            # These should be None (unmapped) since the menu doesn't use them
            if action_left is not None:
                pytest.fail(
                    f"{description}: D-pad LEFT mapped to {action_left.name}, "
                    f"but this is a vertical-only menu. Remove unnecessary mapping."
                )
            if action_right is not None:
                pytest.fail(
                    f"{description}: D-pad RIGHT mapped to {action_right.name}, "
                    f"but this is a vertical-only menu. Remove unnecessary mapping."
                )


class TestAnalogStickMenuSupport:
    """Left stick X axis gives NAVIGATE_LEFT/RIGHT in menus with horizontal controls."""

    @pytest.mark.parametrize(
        "context",
        [
            InputContext.GRAPHICS_PREVIEW,
            InputContext.SETTINGS_MENU,
            InputContext.HELP,
            InputContext.LORE_VIEWER,
        ],
    )
    @pytest.mark.parametrize(
        "value, expected",
        [(32767, InputAction.NAVIGATE_RIGHT), (-32767, InputAction.NAVIGATE_LEFT)],
    )
    def test_left_stick_x_axis_navigates(self, context, value, expected):
        from unittest.mock import Mock

        from rsp.ui.menu_help_lore import HelpMenu

        handler = HelpMenu().gamepad_handler
        handler._get_settings = Mock(return_value=None)  # keep the defaults below
        analog = handler.analog_handler
        analog.deadzone = 0.2
        analog.threshold = 0.5
        analog.last_menu_move_time = -1.0

        event = tcod.event.ControllerAxis(
            type="CONTROLLERAXISMOTION",
            which=0,
            axis=tcod.sdl.joystick.ControllerAxis.LEFTX,
            value=value,
        )
        assert handler.handle_axis_event(event, context) == expected

    def test_left_stick_x_axis_ignored_in_main_menu(self):
        from unittest.mock import Mock

        from rsp.ui.menu_help_lore import HelpMenu

        handler = HelpMenu().gamepad_handler
        handler._get_settings = Mock(return_value=None)
        handler.analog_handler.last_menu_move_time = -1.0
        event = tcod.event.ControllerAxis(
            type="CONTROLLERAXISMOTION",
            which=0,
            axis=tcod.sdl.joystick.ControllerAxis.LEFTX,
            value=32767,
        )
        assert handler.handle_axis_event(event, InputContext.MAIN_MENU) is None
