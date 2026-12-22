"""
Stick drift compensation tests.

A worn stick rests at a small non-zero value. The radial deadzone must filter it so
the player never moves on their own, while real deflections still register.

Every check polls past the 30ms settling period: a single poll always returns None
while settling, so it would pass even with no deadzone at all.

Uses the game_with_gamepad and mock_time fixtures from tests/conftest.py.
"""

import tcod.event
import tcod.sdl.joystick

from rsp.core.config import GameConfig
from tests.conftest import get_movement_with_settling

CA = tcod.sdl.joystick.ControllerAxis
SETTLE = GameConfig.ANALOG_SETTLING_PERIOD + 0.005


def _send(input_handler, axis, fraction):
    event = tcod.event.ControllerAxis(
        type="CONTROLLERAXISMOTION", which=0, axis=axis, value=int(32767 * fraction)
    )
    input_handler.handle_controller_axis(event)


def _settled_gameplay_poll(analog, game, mock_time):
    """Poll twice with the settling period in between, as the game loop would."""
    analog.get_left_stick_movement_gameplay(game.turn)
    mock_time.advance(SETTLE)
    return analog.get_left_stick_movement_gameplay(game.turn)


class TestDeadzoneFiltering:
    def test_stick_at_10_percent_ignored(self, game_with_gamepad, mock_time):
        """Stick resting at 10% must not move the player."""
        game, input_handler, _ = game_with_gamepad
        analog = input_handler.gamepad_handler.analog_handler

        _send(input_handler, CA.LEFTX, 0.10)
        assert analog.left_x == int(32767 * 0.10)
        assert _settled_gameplay_poll(analog, game, mock_time) is None

    def test_negative_drift_filtered(self, game_with_gamepad, mock_time):
        game, input_handler, _ = game_with_gamepad
        analog = input_handler.gamepad_handler.analog_handler

        _send(input_handler, CA.LEFTX, -0.10)
        assert _settled_gameplay_poll(analog, game, mock_time) is None

    def test_stick_at_5_percent_after_release_counts_as_centered(
        self, game_with_gamepad, mock_time
    ):
        """A stick that springs back to 5% instead of 0 releases the direction lock."""
        game, input_handler, _ = game_with_gamepad
        analog = input_handler.gamepad_handler.analog_handler

        assert get_movement_with_settling(analog, game.turn, 32767, 0, mock_time) == (1, 0)

        analog.update_left_stick(x=int(32767 * 0.05), y=0)
        mock_time.advance(GameConfig.GAMEPLAY_MOVEMENT_INITIAL_DELAY + 0.05)
        assert analog.get_left_stick_movement_gameplay(game.turn) is None
        assert analog.last_gameplay_direction == (0, 0), "lock released"

    def test_drift_then_real_deflection(self, game_with_gamepad, mock_time):
        """Drift is ignored, and a real push afterwards still moves after settling."""
        game, input_handler, _ = game_with_gamepad
        analog = input_handler.gamepad_handler.analog_handler

        analog.update_left_stick(x=int(32767 * 0.14), y=0)
        assert _settled_gameplay_poll(analog, game, mock_time) is None

        movement = get_movement_with_settling(analog, game.turn, int(32767 * 0.35), 0, mock_time)
        assert movement == (1, 0)


class TestRadialDeadzone:
    def test_diagonal_drift_filtered_by_radial_deadzone(self, game_with_gamepad, mock_time):
        """(10%, 10%) is 14.1% magnitude, inside the 15% radial deadzone."""
        game, input_handler, _ = game_with_gamepad
        analog = input_handler.gamepad_handler.analog_handler

        _send(input_handler, CA.LEFTX, 0.10)
        _send(input_handler, CA.LEFTY, 0.10)
        assert _settled_gameplay_poll(analog, game, mock_time) is None

    def test_diagonal_above_deadzone_registers(self, game_with_gamepad, mock_time):
        """(28%, 28%) is 39.6% magnitude and registers as south-east."""
        game, input_handler, _ = game_with_gamepad
        analog = input_handler.gamepad_handler.analog_handler

        value = int(32767 * 0.28)
        assert get_movement_with_settling(analog, game.turn, value, value, mock_time) == (1, 1)


class TestDeadzoneConsistency:
    def test_drift_ignored_in_gameplay_and_menus(self, game_with_gamepad, mock_time):
        game, input_handler, _ = game_with_gamepad
        analog = input_handler.gamepad_handler.analog_handler

        _send(input_handler, CA.LEFTX, 0.10)
        assert _settled_gameplay_poll(analog, game, mock_time) is None
        assert analog.get_left_stick_movement_menu() is None

    def test_right_stick_drift_does_not_move_cursor(self, game_with_gamepad, mock_time):
        """The look/targeting cursor uses the same deadzone."""
        game, input_handler, _ = game_with_gamepad
        analog = input_handler.gamepad_handler.analog_handler

        _send(input_handler, CA.RIGHTX, 0.10)
        analog.get_right_stick_movement()
        mock_time.advance(SETTLE)
        assert analog.get_right_stick_movement() is None

    def test_zero_value_never_moves(self, game_with_gamepad, mock_time):
        game, input_handler, _ = game_with_gamepad
        analog = input_handler.gamepad_handler.analog_handler

        _send(input_handler, CA.LEFTX, 0.0)
        assert _settled_gameplay_poll(analog, game, mock_time) is None
