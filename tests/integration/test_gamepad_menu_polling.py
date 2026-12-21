"""
Gamepad stick navigation in menu contexts.

Covers which axis produces which navigation action in each menu context, and the
menu-side stick state (direction change, release). Auto-repeat timing is in
test_gamepad_auto_repeat.py; the game loop's per-frame poll is in
test_loop_gamepad_polling.py.
"""

from types import SimpleNamespace

import pytest
import tcod.event
import tcod.sdl.joystick

from rsp.input.actions import InputAction, InputContext
from rsp.input.analog import AnalogStickHandler
from rsp.input.gamepad import GamepadInputHandler
from rsp.input.mappings import InputMapper

CA = tcod.sdl.joystick.ControllerAxis


@pytest.fixture
def gamepad():
    """Gamepad handler with default settings and no game engine."""
    game = SimpleNamespace(settings=SimpleNamespace(), turn=0)
    return GamepadInputHandler(InputMapper(), game=game)


@pytest.fixture
def analog_handler():
    """Create standalone analog handler for timing tests."""
    return AnalogStickHandler(deadzone=0.15, threshold=0.3, direction_locking=True)


def _axis(axis, value):
    return tcod.event.ControllerAxis(type="CONTROLLERAXISMOTION", which=0, axis=axis, value=value)


@pytest.mark.parametrize(
    "context, axis, value, expected",
    [
        (InputContext.MAIN_MENU, CA.LEFTY, -32000, InputAction.NAVIGATE_UP),
        (InputContext.MAIN_MENU, CA.LEFTX, 32000, None),  # vertical-only menu
        (InputContext.SETTINGS_MENU, CA.LEFTY, 32000, InputAction.NAVIGATE_DOWN),
        (InputContext.SETTINGS_MENU, CA.LEFTX, 32000, InputAction.NAVIGATE_RIGHT),
        (InputContext.ACHIEVEMENTS_SCREEN, CA.LEFTY, 32000, InputAction.NAVIGATE_DOWN),
        (InputContext.HELP, CA.LEFTX, 32000, InputAction.NAVIGATE_RIGHT),
        (InputContext.HELP, CA.LEFTY, 32000, InputAction.NAVIGATE_DOWN),
        (InputContext.LORE_VIEWER, CA.LEFTX, -32000, InputAction.NAVIGATE_LEFT),
        (InputContext.LORE_VIEWER, CA.LEFTY, -32000, InputAction.NAVIGATE_UP),
        (InputContext.GRAPHICS_PREVIEW, CA.LEFTX, 32000, InputAction.NAVIGATE_RIGHT),
        (InputContext.GRAPHICS_PREVIEW, CA.LEFTY, 32000, InputAction.NAVIGATE_DOWN),
        (InputContext.INVENTORY, CA.LEFTY, -32000, InputAction.NAVIGATE_UP),
    ],
)
def test_menu_stick_axis_to_navigation(gamepad, context, axis, value, expected):
    """First deflection in a menu navigates immediately, on the axes that menu uses."""
    assert gamepad.handle_axis_event(_axis(axis, value), context) == expected


def test_x_then_y_in_two_axis_menu(gamepad):
    """In a two-axis menu, an X event then a Y event each navigate once."""
    assert (
        gamepad.handle_axis_event(_axis(CA.LEFTX, 32000), InputContext.SETTINGS_MENU)
        == InputAction.NAVIGATE_RIGHT
    )
    assert (
        gamepad.handle_axis_event(_axis(CA.LEFTY, 32000), InputContext.SETTINGS_MENU)
        == InputAction.NAVIGATE_DOWN
    )


class TestMenuStickState:
    def test_direction_change_allows_immediate_movement(self, analog_handler):
        """Changing direction while held should move immediately each time."""
        handler = analog_handler

        handler.update_left_stick(x=0, y=-32000)
        assert handler.get_left_stick_movement_menu() == (0, -1)

        handler.update_left_stick(x=0, y=32000)
        assert handler.get_left_stick_movement_menu() == (0, 1)

        handler.update_left_stick(x=-32000, y=0)
        assert handler.get_left_stick_movement_menu() == (-1, 0)

    def test_stick_release_resets_menu_state(self, analog_handler, mock_time):
        """Releasing the stick resets timing, so a re-push in the same direction is immediate."""
        handler = analog_handler

        handler.update_left_stick(x=0, y=-32000)
        assert handler.get_left_stick_movement_menu() == (0, -1)

        handler.update_left_stick(x=0, y=0)
        assert handler.get_left_stick_movement_menu() is None

        mock_time.advance(0.05)
        handler.update_left_stick(x=0, y=-32000)
        assert handler.get_left_stick_movement_menu() == (0, -1)


def test_achievements_repeat_rate_is_faster(gamepad):
    """Long scrolling lists repeat faster than normal menus."""
    assert gamepad.get_repeat_rate(InputContext.ACHIEVEMENTS_SCREEN) < gamepad.get_repeat_rate(
        InputContext.MAIN_MENU
    )
