"""
End-to-end gamepad tests: real GameEngine and InputHandler, gamepad input only.

Focus: can you play with only a controller? Each test sends real tcod controller
events through InputHandler and checks the resulting game state.
"""

import pytest
import tcod.event
import tcod.sdl.joystick

from rsp.core.config import GameSettings
from rsp.core.engine import GameEngine
from rsp.input.handler import InputHandler
from rsp.systems.audio import NullSoundManager

CB = tcod.sdl.joystick.ControllerButton
CA = tcod.sdl.joystick.ControllerAxis


@pytest.fixture
def game_setup():
    """Real game engine and input handler, starting in gameplay (no window needed)."""
    settings = GameSettings()
    settings.graphics_mode = "text"
    game = GameEngine(settings=settings, sound_manager=NullSoundManager(settings))
    input_handler = InputHandler(game, renderer=None)

    # Clear any starting dialogue so tests start in gameplay mode
    game.dialogue_state.active_dialogue = None
    game.dialogue_state.dialogue_history = []
    return game, input_handler


class TestGamepadUINavigation:
    """Test opening and navigating UI screens with gamepad."""

    def test_start_button_triggers_menu_exit(self, game_setup):
        """Start button triggers exit to main menu (pause)."""
        game, input_handler = game_setup

        # Press Start button
        start_event = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN", which=0, button=CB.START, pressed=True
        )

        # This should return False to signal exit to menu
        result = input_handler.handle_controller_button(start_event)

        # Result should be False (exit to main menu)
        assert result is False, "Start button should return False (exit to menu)"

    def test_select_button_opens_help(self, game_setup):
        """Select/Back button opens help screen."""
        game, input_handler = game_setup

        assert game.show_help is False, "Help should start closed"

        # Press Select/Back button
        select_event = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN", which=0, button=CB.BACK, pressed=True
        )

        input_handler.handle_controller_button(select_event)

        # Help should be open
        assert game.show_help is True, "Select button should open help"


class TestGamepadLookMode:
    """Test look mode activation and cursor control with gamepad."""

    def test_left_trigger_toggles_look_mode(self, game_setup):
        """Left trigger activates look mode."""
        game, input_handler = game_setup

        assert game.look_mode is False, "Look mode should start inactive"

        # Set trigger to unpressed first
        lt_unpressed = tcod.event.ControllerAxis(
            type="CONTROLLERAXISMOTION", which=0, axis=CA.TRIGGERLEFT, value=0
        )
        input_handler.handle_controller_axis(lt_unpressed)

        # Now press trigger
        lt_pressed = tcod.event.ControllerAxis(
            type="CONTROLLERAXISMOTION", which=0, axis=CA.TRIGGERLEFT, value=30000  # ~91% pressed
        )

        input_handler.handle_controller_axis(lt_pressed)

        # Look mode should activate
        assert game.look_mode is True, "Left trigger should activate look mode"


class TestGamepadFullWorkflow:
    """Test complete gameplay workflows using only gamepad."""

    def test_can_move_and_wait_with_gamepad_only(self, game_setup):
        """Verify basic gameplay loop works with only gamepad."""
        game, input_handler = game_setup

        initial_x = game.player.x
        initial_y = game.player.y
        initial_turn = game.turn

        # Move north with D-pad
        dpad_up = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN", which=0, button=CB.DPAD_UP, pressed=True
        )
        input_handler.handle_controller_button(dpad_up)

        # Should have moved
        assert game.player.y < initial_y, "Should move north"
        assert game.turn > initial_turn, "Turn should advance"

        # Wait with A button
        current_turn = game.turn
        a_button = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN", which=0, button=CB.A, pressed=True
        )
        input_handler.handle_controller_button(a_button)

        # Turn should advance (waited)
        assert game.turn > current_turn, "Wait should advance turn"

    def test_can_open_and_close_menus_with_gamepad(self, game_setup):
        """Verify menu navigation works with gamepad."""
        game, input_handler = game_setup

        # Open inventory with Y button (standard Xbox layout)
        y_button = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN", which=0, button=CB.Y, pressed=True
        )
        input_handler.handle_controller_button(y_button)
        assert game.show_inventory is True, "Y button should open inventory"

        # Close with B button (standard Xbox layout: B=cancel)
        b_button_cancel = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN", which=0, button=CB.B, pressed=True
        )
        input_handler.handle_controller_button(b_button_cancel)
        assert (
            game.show_inventory is False
        ), "B button should close inventory (standard Xbox layout)"

        # Note: Help menu test skipped because it requires renderer for proper menu handling
        # The individual test_select_button_opens_help verifies help opens correctly
