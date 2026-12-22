"""
Tests for Phase 2 and Phase 3: Gamepad Event Handling and Default Bindings.

Tests GamepadInputHandler, device management, button/axis event processing,
swap sticks, trigger edge detection, and the default gamepad button map.
"""

from unittest.mock import Mock

import pytest
import tcod.event
import tcod.sdl.joystick

from rsp.input.actions import InputAction, InputContext
from rsp.input.analog import AnalogStickHandler
from rsp.input.gamepad import GamepadInputHandler
from rsp.input.mappings import InputMapper

# Shorthand for controller enums
CB = tcod.sdl.joystick.ControllerButton
CA = tcod.sdl.joystick.ControllerAxis


class TestGamepadInputHandler:
    """Test GamepadInputHandler initialization and basic functionality (Phase 2)."""

    def test_handler_initializes_without_controllers(self):
        """Test that handler initializes with no controllers."""
        mapper = InputMapper()
        handler = GamepadInputHandler(mapper)

        assert handler is not None
        assert len(handler.controllers) == 0
        assert handler.input_mapper is mapper
        assert handler.analog_handler is not None

    def test_handler_initializes_with_controllers(self):
        """Test that handler accepts initial controllers."""
        mapper = InputMapper()
        mock_controller = Mock()
        mock_controller.name = "Test Controller"
        initial_controllers = {mock_controller}

        handler = GamepadInputHandler(mapper, initial_controllers=initial_controllers)

        assert len(handler.controllers) == 1
        assert mock_controller in handler.controllers

    def test_analog_handler_created_automatically(self):
        """Test that analog handler is created during init."""
        mapper = InputMapper()
        handler = GamepadInputHandler(mapper)

        assert isinstance(handler.analog_handler, AnalogStickHandler)


class TestGamepadDeviceManagement:
    """Test controller device connection/disconnection (Phase 2)."""

    def test_handle_device_added(self):
        """Test that device added event adds controller to set."""
        mapper = InputMapper()
        handler = GamepadInputHandler(mapper)

        # Create mock controller with event
        mock_event = Mock(spec=tcod.event.ControllerDevice)
        mock_event.type = "CONTROLLERDEVICEADDED"
        mock_controller = Mock()
        mock_controller.name = "Xbox Controller"
        mock_event.controller = mock_controller

        handler.handle_device_event(mock_event)

        assert len(handler.controllers) == 1
        assert mock_controller in handler.controllers

    def test_handle_device_added_with_game_message(self):
        """Test that device added shows message in game."""
        mapper = InputMapper()
        mock_game = Mock()
        mock_game.message_log = Mock()
        handler = GamepadInputHandler(mapper, game=mock_game)

        mock_event = Mock(spec=tcod.event.ControllerDevice)
        mock_event.type = "CONTROLLERDEVICEADDED"
        mock_controller = Mock()
        mock_controller.name = "PS5 Controller"
        mock_event.controller = mock_controller

        handler.handle_device_event(mock_event)

        message = mock_game.message_log.add_message.call_args[0][0]
        assert message == "Controller connected"


class TestGamepadAxisEvents:
    """Test gamepad analog stick and trigger events (Phase 2 & 3)."""

    def test_left_stick_updates_analog_handler_state(self):
        """Test that left stick axis events update analog handler."""
        mapper = InputMapper()
        handler = GamepadInputHandler(mapper)

        # Simulate left stick X-axis movement
        mock_event = Mock()
        mock_event.axis = CA.LEFTX
        mock_event.value = 16384  # 50% deflection right

        handler.handle_axis_event(mock_event, InputContext.GAMEPLAY)

        # Verify analog handler state updated
        assert handler.analog_handler.left_x == 16384

    def test_right_stick_updates_analog_handler_state(self):
        """Test that right stick updates are tracked."""
        mapper = InputMapper()
        handler = GamepadInputHandler(mapper)

        mock_event_x = Mock()
        mock_event_x.axis = CA.RIGHTX
        mock_event_x.value = 10000

        mock_event_y = Mock()
        mock_event_y.axis = CA.RIGHTY
        mock_event_y.value = -15000

        handler.handle_axis_event(mock_event_x, InputContext.GAMEPLAY)
        handler.handle_axis_event(mock_event_y, InputContext.GAMEPLAY)

        assert handler.analog_handler.right_x == 10000
        assert handler.analog_handler.right_y == -15000


class TestDefaultGamepadBindings:
    """Default button map from default_bindings.json, as seen through the handler."""

    @pytest.mark.parametrize(
        "button, context, expected",
        [
            (CB.A, InputContext.GAMEPLAY, InputAction.WAIT),
            (CB.B, InputContext.GAMEPLAY, InputAction.CANCEL),
            (CB.X, InputContext.GAMEPLAY, InputAction.EXPLOIT_SLOT_1),
            (CB.Y, InputContext.GAMEPLAY, InputAction.TOGGLE_INVENTORY),
            (CB.START, InputContext.GAMEPLAY, InputAction.EXIT_TO_MENU),
            (CB.BACK, InputContext.GAMEPLAY, InputAction.TOGGLE_HELP),
            (CB.RIGHTSHOULDER, InputContext.GAMEPLAY, InputAction.EXPLOIT_CYCLE_NEXT),
            (CB.LEFTSHOULDER, InputContext.GAMEPLAY, InputAction.EXPLOIT_CYCLE_PREV),
            (CB.DPAD_UP, InputContext.GAMEPLAY, InputAction.MOVE_NORTH),
            (CB.DPAD_DOWN, InputContext.GAMEPLAY, InputAction.MOVE_SOUTH),
            (CB.DPAD_LEFT, InputContext.GAMEPLAY, InputAction.MOVE_WEST),
            (CB.DPAD_RIGHT, InputContext.GAMEPLAY, InputAction.MOVE_EAST),
            (CB.A, InputContext.INVENTORY, InputAction.CONFIRM),
            (CB.B, InputContext.INVENTORY, InputAction.CANCEL),
            (CB.DPAD_UP, InputContext.MAIN_MENU, InputAction.NAVIGATE_UP),
        ],
    )
    def test_default_button_map(self, button, context, expected):
        handler = GamepadInputHandler(InputMapper())
        event = Mock(button=button, pressed=True)
        assert handler.handle_button_event(event, context) == expected

    def test_option_c_triggers_in_gameplay(self):
        """Test Option C trigger mappings (RT = execute, LT = look)."""
        mapper = InputMapper()
        mock_game = Mock()
        mock_game.turn = 0
        handler = GamepadInputHandler(mapper, game=mock_game)

        # RT = Execute selected exploit (test rising edge)
        unpressed_rt = Mock()
        unpressed_rt.axis = CA.TRIGGERRIGHT
        unpressed_rt.value = 0
        handler.handle_axis_event(unpressed_rt, InputContext.GAMEPLAY)

        pressed_rt = Mock()
        pressed_rt.axis = CA.TRIGGERRIGHT
        pressed_rt.value = 30000  # Pressed
        assert (
            handler.handle_axis_event(pressed_rt, InputContext.GAMEPLAY)
            == InputAction.EXPLOIT_EXECUTE
        )

        # LT = Look mode (test rising edge)
        unpressed_lt = Mock()
        unpressed_lt.axis = CA.TRIGGERLEFT
        unpressed_lt.value = 0
        handler.handle_axis_event(unpressed_lt, InputContext.GAMEPLAY)

        pressed_lt = Mock()
        pressed_lt.axis = CA.TRIGGERLEFT
        pressed_lt.value = 30000
        assert (
            handler.handle_axis_event(pressed_lt, InputContext.GAMEPLAY)
            == InputAction.TOGGLE_LOOK_MODE
        )


class TestRightStickBehavior:
    """Test Phase 3 right stick auto-look mode and cursor control."""

    def test_right_stick_magnitude_calculation(self):
        """Test that right stick magnitude is calculated correctly."""
        mapper = InputMapper()
        handler = GamepadInputHandler(mapper)

        # Set right stick to 50% northeast
        handler.analog_handler.update_right_stick(x=16384, y=-16384)

        magnitude = handler.analog_handler.get_right_stick_magnitude()

        # Should be roughly 0.5 (after deadzone scaling)
        assert 0.3 < magnitude < 0.7


class TestTriggerEdgeDetection:
    """Test trigger edge detection (fire once per press, not continuously)."""

    def test_trigger_fires_once_per_press(self):
        """Test that trigger only fires on rising edge, not while held."""
        mapper = InputMapper()
        handler = GamepadInputHandler(mapper)

        # First press should fire
        pressed1 = handler.analog_handler.check_trigger_pressed(30000, is_right_trigger=True)
        assert pressed1 is True

        # Holding trigger should NOT fire again
        pressed2 = handler.analog_handler.check_trigger_pressed(30000, is_right_trigger=True)
        assert pressed2 is False

        # Releasing and pressing again should fire
        handler.analog_handler.check_trigger_pressed(0, is_right_trigger=True)  # Release
        pressed3 = handler.analog_handler.check_trigger_pressed(
            30000, is_right_trigger=True
        )  # Press
        assert pressed3 is True

    def test_left_and_right_triggers_tracked_independently(self):
        """Test that left and right triggers have separate edge detection."""
        mapper = InputMapper()
        handler = GamepadInputHandler(mapper)

        # Press right trigger
        rt_pressed = handler.analog_handler.check_trigger_pressed(30000, is_right_trigger=True)
        assert rt_pressed is True

        # Press left trigger (should fire even though RT held)
        lt_pressed = handler.analog_handler.check_trigger_pressed(30000, is_right_trigger=False)
        assert lt_pressed is True

        # Holding both should not fire
        assert handler.analog_handler.check_trigger_pressed(30000, is_right_trigger=True) is False
        assert handler.analog_handler.check_trigger_pressed(30000, is_right_trigger=False) is False


class TestMovementGatingReset:
    """Test that movement gating can be reset between contexts."""

    def test_reset_movement_gating(self):
        """Test that gameplay movement gating resets correctly."""
        handler = AnalogStickHandler()

        # Set up some gameplay movement state
        handler.last_gameplay_move_time = 123.456
        handler.gameplay_is_repeating = True
        handler.last_gameplay_direction = (1, 0)

        # Reset gating
        handler.reset_movement_gating()

        # Check all state is cleared
        assert handler.last_gameplay_move_time == -1.0
        assert handler.gameplay_is_repeating is False
        assert handler.last_gameplay_direction == (0, 0)


class TestSwapSticksFeature:
    """Test the swap sticks accessibility feature."""

    def test_left_stick_triggers_look_mode_with_swap(self):
        """With swap_sticks enabled, left stick triggers look mode (not movement)."""
        mapper = InputMapper()
        mock_game = Mock()
        mock_game.turn = 0
        mock_settings = Mock()
        mock_settings.gamepad_enabled = True
        mock_settings.gamepad_swap_sticks = True  # Swap enabled
        mock_settings.gamepad_deadzone = 0.15
        mock_settings.gamepad_threshold = 0.20
        mock_settings.gamepad_direction_locking = True
        mock_game.settings = mock_settings

        handler = GamepadInputHandler(mapper, game=mock_game)

        # Send left stick X event with high value (above look mode threshold)
        mock_event = Mock()
        mock_event.axis = CA.LEFTX
        mock_event.value = 25000

        # Physical left stick value is stored in left_x (no storage swap)
        handler.handle_axis_event(mock_event, InputContext.GAMEPLAY)
        assert handler.analog_handler.left_x == 25000

        # With swap enabled, left stick triggers look mode
        result = handler.handle_axis_event(mock_event, InputContext.GAMEPLAY)
        assert result == InputAction.TOGGLE_LOOK_MODE

    def test_right_stick_controls_movement_with_swap(self):
        """With swap_sticks enabled, right stick controls gameplay movement."""
        import time

        mapper = InputMapper()
        mock_game = Mock()
        mock_game.turn = 0
        mock_settings = Mock()
        mock_settings.gamepad_enabled = True
        mock_settings.gamepad_swap_sticks = True  # Swap enabled
        mock_settings.gamepad_deadzone = 0.15
        mock_settings.gamepad_threshold = 0.20
        mock_settings.gamepad_direction_locking = True
        mock_game.settings = mock_settings

        handler = GamepadInputHandler(mapper, game=mock_game)

        # Send right stick Y event (downward)
        mock_event = Mock()
        mock_event.axis = CA.RIGHTY
        mock_event.value = 25000  # Strong downward

        # Physical right stick value is stored in right_y (no storage swap)
        handler.handle_axis_event(mock_event, InputContext.GAMEPLAY)
        assert handler.analog_handler.right_y == 25000

        # Bypass settling period by pre-setting the settling start time in the past
        analog = handler.analog_handler
        analog._settling_start_time = time.time() - 0.1  # Started settling 100ms ago
        analog.last_gameplay_move_time = -1.0  # Still in first-deflection state

        # Now call should complete settling and return movement
        result = handler.handle_axis_event(mock_event, InputContext.GAMEPLAY)

        # With swap enabled, right stick triggers movement (south)
        assert result == InputAction.MOVE_SOUTH

    def test_storage_not_swapped_read_is_swapped(self):
        """Test that physical stick data is stored without swap - swap happens at read time."""
        mapper = InputMapper()
        mock_game = Mock()
        mock_game.turn = 0
        mock_settings = Mock()
        mock_settings.gamepad_enabled = True
        mock_settings.gamepad_swap_sticks = True
        mock_settings.gamepad_deadzone = 0.15
        mock_settings.gamepad_threshold = 0.20
        mock_settings.gamepad_direction_locking = True
        mock_game.settings = mock_settings

        handler = GamepadInputHandler(mapper, game=mock_game)

        # Send all 4 axis events
        events = [
            (CA.LEFTX, 10000),
            (CA.LEFTY, 11000),
            (CA.RIGHTX, 12000),
            (CA.RIGHTY, 13000),
        ]

        for axis, value in events:
            mock_event = Mock()
            mock_event.axis = axis
            mock_event.value = value
            handler.handle_axis_event(mock_event, InputContext.GAMEPLAY)

        # Storage is NOT swapped - physical values stay in their physical variables
        assert handler.analog_handler.left_x == 10000  # LEFTX -> left_x (physical)
        assert handler.analog_handler.left_y == 11000  # LEFTY -> left_y (physical)
        assert handler.analog_handler.right_x == 12000  # RIGHTX -> right_x (physical)
        assert handler.analog_handler.right_y == 13000  # RIGHTY -> right_y (physical)

        # The swap happens at READ time when calling movement/look methods

    def test_swap_sticks_defaults_to_false(self):
        """Test that swap_sticks defaults to False when setting is missing."""
        mapper = InputMapper()
        mock_game = Mock()
        mock_game.turn = 0
        mock_settings = Mock(spec=[])  # Empty spec - no attributes
        mock_game.settings = mock_settings

        handler = GamepadInputHandler(mapper, game=mock_game)

        # Without the setting, the LEFT stick must navigate menus (no swap)
        mock_event = Mock()
        mock_event.axis = CA.LEFTY
        mock_event.value = 25000

        action = handler.handle_axis_event(mock_event, InputContext.MAIN_MENU)
        assert action == InputAction.NAVIGATE_DOWN

    def test_swap_sticks_produces_navigation_in_menu_with_right_stick(self):
        """With swap_sticks, right stick should produce navigation actions in menus."""
        mapper = InputMapper()
        mock_game = Mock()
        mock_game.turn = 0
        mock_settings = Mock()
        mock_settings.gamepad_enabled = True
        mock_settings.gamepad_swap_sticks = True  # Swap enabled
        mock_settings.gamepad_deadzone = 0.15
        mock_settings.gamepad_threshold = 0.20
        mock_settings.gamepad_direction_locking = True
        mock_game.settings = mock_settings

        handler = GamepadInputHandler(mapper, game=mock_game)

        # Send right stick Y event (with swap, this should control menu navigation)
        mock_event = Mock()
        mock_event.axis = CA.RIGHTY
        mock_event.value = 25000  # Strong downward push

        action = handler.handle_axis_event(mock_event, InputContext.MAIN_MENU)

        # Should produce NAVIGATE_DOWN since right stick now controls menus
        assert action == InputAction.NAVIGATE_DOWN

    def test_swap_sticks_no_navigation_from_left_stick_in_menu(self):
        """With swap_sticks, left stick should NOT produce navigation in menus."""
        mapper = InputMapper()
        mock_game = Mock()
        mock_game.turn = 0
        mock_settings = Mock()
        mock_settings.gamepad_enabled = True
        mock_settings.gamepad_swap_sticks = True  # Swap enabled
        mock_settings.gamepad_deadzone = 0.15
        mock_settings.gamepad_threshold = 0.20
        mock_settings.gamepad_direction_locking = True
        mock_game.settings = mock_settings

        handler = GamepadInputHandler(mapper, game=mock_game)

        # Send left stick Y event (with swap, this controls cursor, not menu nav)
        mock_event = Mock()
        mock_event.axis = CA.LEFTY
        mock_event.value = 25000  # Strong downward push

        action = handler.handle_axis_event(mock_event, InputContext.MAIN_MENU)

        # Should NOT produce navigation action (left stick is for cursor now)
        assert action is None


class TestDeltaToMovementAction:
    """Test the _delta_to_movement_action helper method."""

    def test_delta_to_movement_action_cardinal_directions(self):
        """Test cardinal direction conversions."""
        mapper = InputMapper()
        handler = GamepadInputHandler(mapper)

        assert handler._delta_to_movement_action(0, -1) == InputAction.MOVE_NORTH
        assert handler._delta_to_movement_action(0, 1) == InputAction.MOVE_SOUTH
        assert handler._delta_to_movement_action(1, 0) == InputAction.MOVE_EAST
        assert handler._delta_to_movement_action(-1, 0) == InputAction.MOVE_WEST

    def test_delta_to_movement_action_diagonal_directions(self):
        """Test diagonal direction conversions."""
        mapper = InputMapper()
        handler = GamepadInputHandler(mapper)

        assert handler._delta_to_movement_action(1, -1) == InputAction.MOVE_NORTHEAST
        assert handler._delta_to_movement_action(-1, -1) == InputAction.MOVE_NORTHWEST
        assert handler._delta_to_movement_action(1, 1) == InputAction.MOVE_SOUTHEAST
        assert handler._delta_to_movement_action(-1, 1) == InputAction.MOVE_SOUTHWEST

    def test_delta_to_movement_action_invalid_returns_none(self):
        """Test that invalid deltas return None."""
        mapper = InputMapper()
        handler = GamepadInputHandler(mapper)

        assert handler._delta_to_movement_action(0, 0) is None
        assert handler._delta_to_movement_action(2, 0) is None
        assert handler._delta_to_movement_action(0, 2) is None


class TestNoSettingsAvailable:
    def test_axis_event_works_without_any_settings(self, monkeypatch):
        """With no game and no GameSettings singleton, defaults apply and input still works."""
        from rsp.core.config import GameSettings

        monkeypatch.setattr(GameSettings, "_instance", None)
        handler = GamepadInputHandler(InputMapper())

        event = Mock(axis=CA.LEFTY, value=25000)
        assert handler.handle_axis_event(event, InputContext.MAIN_MENU) == InputAction.NAVIGATE_DOWN
        assert handler.analog_handler.deadzone == AnalogStickHandler().deadzone
