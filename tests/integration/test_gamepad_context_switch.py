"""
Gamepad state across context transitions.

- A button release after a dialogue closes must not act in gameplay
- A stick held through a settings open/close keeps its normal repeat schedule

Context priority is in tests/unit/test_gamepad_integration.py::TestContextDetection.
A stick held into the inventory is in test_loop_gamepad_polling.py.
"""

import tcod.event
import tcod.sdl.joystick

from rsp.input.actions import InputContext

# Settling period for analog stick (30ms in implementation, use 35ms for safety)
SETTLING_PERIOD_SEC = 0.035

# Shortcuts
CB = tcod.sdl.joystick.ControllerButton
CA = tcod.sdl.joystick.ControllerAxis


class TestButtonHeldDuringTransition:
    """Test button state cleanup during context transitions."""

    def test_button_held_during_dialogue_close(self, game_with_gamepad):
        """A button held during dialogue should not trigger wait action when dialogue closes."""
        game, input_handler, controller = game_with_gamepad

        # Start dialogue
        import tcod.event

        from rsp.ui.dialogue import DialogueBox

        # Use KeySym(ord('y')) for cross-platform compatibility (KeySym.y doesn't exist on Linux)
        dialogue = DialogueBox(
            title="Test Dialogue",
            message="Test dialogue text",
            options=["[Y] Confirm"],
            valid_keys=[tcod.event.KeySym(ord("y"))],
            title_color=(255, 255, 255),
            message_color=(255, 255, 255),
            border_color=(255, 255, 255),
            bg_color=(0, 0, 0),
            format_data={},
            priority=1,
        )
        game.dialogue_state.active_dialogue = dialogue

        # Hold A button during dialogue
        press_event = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN", which=0, button=CB.A, pressed=True
        )
        result = input_handler.handle_controller_button(press_event)
        # In dialogue, A button confirms selection
        assert result is True  # Handled in dialogue context

        # Close dialogue
        game.dialogue_state.active_dialogue = None
        game.dialogue_state.current_options = []

        # Context should now be gameplay
        assert input_handler._get_current_context() == InputContext.GAMEPLAY

        # Releasing A after the dialogue closed must not act as a gameplay WAIT
        turn = game.turn
        release_event = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONUP", which=0, button=CB.A, pressed=False
        )
        assert input_handler.handle_controller_button(release_event) is None
        assert game.turn == turn
        assert input_handler.gamepad_handler.button_held is None
        assert input_handler.gamepad_handler.get_button_repeat_action(InputContext.GAMEPLAY) is None


class TestStickHeldDuringPause:
    """Test stick state during pause/unpause transitions."""

    def test_stick_held_pause_unpause(self, game_with_gamepad, mock_time):
        """A stick still held after closing settings keeps repeating on the normal schedule."""
        from rsp.core.config import GameConfig

        game, input_handler, controller = game_with_gamepad
        analog = input_handler.gamepad_handler.analog_handler

        # Hold stick north (directly update analog handler)
        analog.update_left_stick(x=0, y=-32767)

        # Wait for settling period then move north
        analog.get_left_stick_movement_gameplay(game.turn)  # Start settling
        mock_time.advance(SETTLING_PERIOD_SEC)
        movement1 = analog.get_left_stick_movement_gameplay(game.turn)
        assert movement1 == (0, -1)

        # Open settings menu (pause)
        game.show_settings = True
        assert input_handler._get_current_context() == InputContext.SETTINGS_MENU

        # Close settings (unpause)
        game.show_settings = False
        assert input_handler._get_current_context() == InputContext.GAMEPLAY

        # Stick still held, needs time delay for auto-repeat (time-based gating)
        mock_time.advance(GameConfig.GAMEPLAY_MOVEMENT_INITIAL_DELAY + 0.05)
        movement2 = analog.get_left_stick_movement_gameplay(game.turn)
        # Stick is still deflected and time has passed, so movement should work
        assert movement2 == (0, -1), "Stick still held should allow continued movement after delay"

        # Stick input should now control inventory navigation, not gameplay movement
