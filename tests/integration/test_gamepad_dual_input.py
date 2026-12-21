"""
Gamepad Dual Input Tests.

Tests scenarios involving simultaneous or mixed input:
- Event + polling input mixing (D-pad then stick)
- Releasing one input while the other is held
- Trigger and look-mode stick with the movement stick deflected

These edge cases can cause state corruption if not handled properly.

Uses the game_with_gamepad fixture from tests/conftest.py.
Uses mock_time fixture for deterministic timing (no flaky time.sleep).
"""

import tcod.event
import tcod.sdl.joystick

from rsp.input.actions import InputAction, InputContext

# Shortcuts
CB = tcod.sdl.joystick.ControllerButton
CA = tcod.sdl.joystick.ControllerAxis

SETTLING_PERIOD_SEC = 0.035


class TestEventPollingMixing:
    """Test mixing D-pad (events) with analog stick (polling)."""

    def test_dpad_press_then_stick_move(self, game_with_gamepad, mock_time):
        """D-pad press followed by stick movement should both work."""
        game, input_handler, _ = game_with_gamepad
        gamepad = input_handler.gamepad_handler
        analog = gamepad.analog_handler

        # D-pad up (event-based)
        dpad_event = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN", which=0, button=CB.DPAD_UP, pressed=True
        )
        dpad_action = gamepad.handle_button_event(dpad_event, InputContext.MAIN_MENU)
        assert dpad_action == InputAction.NAVIGATE_UP

        # D-pad tracking should be active
        assert gamepad.button_held == CB.DPAD_UP

        # Now move stick (separate input path)
        analog.update_left_stick(x=0, y=32000)  # Down
        mock_time.advance(SETTLING_PERIOD_SEC)
        stick_movement = analog.get_left_stick_movement_menu()

        # Stick should also produce movement (independent of D-pad)
        assert stick_movement is not None
        assert stick_movement == (0, 1)  # Down

    def test_stick_move_then_dpad_press(self, game_with_gamepad, mock_time):
        """Stick movement followed by D-pad press should both work."""
        game, input_handler, _ = game_with_gamepad
        gamepad = input_handler.gamepad_handler
        analog = gamepad.analog_handler

        # Move stick first
        analog.update_left_stick(x=32000, y=0)  # Right
        mock_time.advance(SETTLING_PERIOD_SEC)
        stick_movement = analog.get_left_stick_movement_menu()
        assert stick_movement == (1, 0)

        # Then D-pad
        dpad_event = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN", which=0, button=CB.DPAD_DOWN, pressed=True
        )
        dpad_action = gamepad.handle_button_event(dpad_event, InputContext.MAIN_MENU)
        assert dpad_action == InputAction.NAVIGATE_DOWN

    def test_simultaneous_dpad_and_stick_no_crash(self, game_with_gamepad):
        """Pressing D-pad while stick is held should not crash."""
        game, input_handler, _ = game_with_gamepad
        gamepad = input_handler.gamepad_handler
        analog = gamepad.analog_handler

        # Hold stick
        analog.update_left_stick(x=32000, y=0)

        # Press D-pad while stick is held
        dpad_event = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN", which=0, button=CB.DPAD_UP, pressed=True
        )

        # Should not raise exception
        action = gamepad.handle_button_event(dpad_event, InputContext.MAIN_MENU)
        assert action == InputAction.NAVIGATE_UP


class TestInputReleaseWhileOtherHeld:
    """Test releasing one input while another is still held."""

    def test_release_dpad_while_stick_held(self, game_with_gamepad):
        """Releasing D-pad while stick is held should clear D-pad state only."""
        game, input_handler, _ = game_with_gamepad
        gamepad = input_handler.gamepad_handler
        analog = gamepad.analog_handler

        # Hold stick
        analog.update_left_stick(x=32000, y=0)

        # Press and release D-pad
        press_event = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN", which=0, button=CB.DPAD_UP, pressed=True
        )
        gamepad.handle_button_event(press_event, InputContext.MAIN_MENU)
        assert gamepad.button_held == CB.DPAD_UP

        release_event = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN", which=0, button=CB.DPAD_UP, pressed=False
        )
        gamepad.handle_button_event(release_event, InputContext.MAIN_MENU)

        # D-pad should be cleared
        assert gamepad.button_held is None

        # Stick should still have data (not cleared)
        assert analog.left_x == 32000

        # Gameplay movement should not be processed in dialogue context
        # (stick data persists but won't trigger movement)

        # Should have valid state (last values)
        # Just verify no crash occurred


class TestTriggerWithStick:
    """Test trigger input combined with stick input."""

    def test_trigger_while_stick_deflected(self, game_with_gamepad):
        """Trigger press while stick is deflected should both work."""
        game, input_handler, _ = game_with_gamepad
        gamepad = input_handler.gamepad_handler
        analog = gamepad.analog_handler

        # Deflect stick
        analog.update_left_stick(x=32000, y=0)

        # Press left trigger (starts at 0)
        trigger_unpressed = tcod.event.ControllerAxis(
            type="CONTROLLERAXISMOTION", which=0, axis=CA.TRIGGERLEFT, value=0
        )
        gamepad.handle_axis_event(trigger_unpressed, InputContext.GAMEPLAY)

        trigger_pressed = tcod.event.ControllerAxis(
            type="CONTROLLERAXISMOTION", which=0, axis=CA.TRIGGERLEFT, value=30000
        )
        action = gamepad.handle_axis_event(trigger_pressed, InputContext.GAMEPLAY)

        # Trigger should fire action
        assert action == InputAction.TOGGLE_LOOK_MODE

        # Stick should still be deflected
        assert analog.left_x == 32000

    def test_stick_during_look_mode(self, game_with_gamepad, mock_time):
        """Right stick moves the look cursor once the settling period has passed."""
        game, input_handler, _ = game_with_gamepad
        gamepad = input_handler.gamepad_handler
        game.look_mode = True

        axis_event = tcod.event.ControllerAxis(
            type="CONTROLLERAXISMOTION", which=0, axis=CA.RIGHTX, value=32000
        )
        assert gamepad.handle_axis_event(axis_event, InputContext.LOOK_MODE) is None, "settling"
        mock_time.advance(SETTLING_PERIOD_SEC)
        assert gamepad.handle_axis_event(axis_event, InputContext.LOOK_MODE) == (
            InputAction.MOVE_EAST
        )


class TestMultipleButtonsHeld:
    """Test multiple buttons being held at once."""

    def test_release_second_button_first_still_tracked(self, game_with_gamepad):
        """If first button released, second button state should remain."""
        game, input_handler, _ = game_with_gamepad
        gamepad = input_handler.gamepad_handler

        # Press both buttons
        first = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN", which=0, button=CB.DPAD_UP, pressed=True
        )
        gamepad.handle_button_event(first, InputContext.MAIN_MENU)

        second = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN", which=0, button=CB.DPAD_DOWN, pressed=True
        )
        gamepad.handle_button_event(second, InputContext.MAIN_MENU)

        # Release first button (not the tracked one)
        first_release = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN", which=0, button=CB.DPAD_UP, pressed=False
        )
        gamepad.handle_button_event(first_release, InputContext.MAIN_MENU)

        # Second button should still be tracked (it wasn't released)
        assert gamepad.button_held == CB.DPAD_DOWN
