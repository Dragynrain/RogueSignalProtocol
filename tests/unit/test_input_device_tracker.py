"""
Tests for game_input_device_tracker.py - Input Device Type Tracking

Tests the module that tracks which input device (keyboard/mouse vs gamepad)
was last used, enabling dynamic help text that matches the active device.
"""


class TestInputDeviceTracker:
    """Tests for device type tracking."""

    def setup_method(self):
        """Reset tracker state before each test."""
        from rsp.input.device_tracker import reset_to_default

        reset_to_default()

    def teardown_method(self):
        """Reset tracker state after each test to prevent pollution."""
        from rsp.input.device_tracker import reset_to_default

        reset_to_default()

    def test_set_gamepad(self):
        """Setting device to GAMEPAD should persist."""
        from rsp.input.device_tracker import InputDeviceType, get_last_device, set_last_device

        set_last_device(InputDeviceType.GAMEPAD)

        assert get_last_device() == InputDeviceType.GAMEPAD

    def test_is_gamepad_active_true(self):
        """is_gamepad_active() returns True when GAMEPAD."""
        from rsp.input.device_tracker import InputDeviceType, is_gamepad_active, set_last_device

        set_last_device(InputDeviceType.GAMEPAD)

        assert is_gamepad_active() is True

    def test_is_gamepad_active_false(self):
        """is_gamepad_active() returns False when KEYBOARD."""
        from rsp.input.device_tracker import InputDeviceType, is_gamepad_active, set_last_device

        set_last_device(InputDeviceType.KEYBOARD)

        assert is_gamepad_active() is False


class TestInputDeviceTrackerReset:
    """Tests for reset functionality."""

    def test_reset_to_default(self):
        """reset_to_default() should set device back to KEYBOARD."""
        from rsp.input.device_tracker import (
            InputDeviceType,
            get_last_device,
            reset_to_default,
            set_last_device,
        )

        # Set to gamepad
        set_last_device(InputDeviceType.GAMEPAD)
        assert get_last_device() == InputDeviceType.GAMEPAD

        # Reset
        reset_to_default()
        assert get_last_device() == InputDeviceType.KEYBOARD


class TestInputHandlersUpdateDevice:
    """The help text follows whichever device sent the last input."""

    def setup_method(self):
        from rsp.input.device_tracker import reset_to_default

        reset_to_default()

    def teardown_method(self):
        from rsp.input.device_tracker import reset_to_default

        reset_to_default()

    def test_gamepad_button_and_axis_switch_to_gamepad(self, game_with_gamepad):
        import tcod.event
        import tcod.sdl.joystick

        from rsp.input.device_tracker import InputDeviceType, get_last_device

        _, input_handler, _ = game_with_gamepad
        button = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN",
            which=0,
            button=tcod.sdl.joystick.ControllerButton.A,
            pressed=True,
        )
        input_handler.handle_controller_button(button)
        assert get_last_device() == InputDeviceType.GAMEPAD

        from rsp.input.device_tracker import reset_to_default

        reset_to_default()
        axis = tcod.event.ControllerAxis(
            type="CONTROLLERAXISMOTION",
            which=0,
            axis=tcod.sdl.joystick.ControllerAxis.LEFTX,
            value=100,
        )
        input_handler.handle_controller_axis(axis)
        assert get_last_device() == InputDeviceType.GAMEPAD

    def test_keydown_switches_back_to_keyboard(self, game_with_gamepad):
        import tcod.event

        from rsp.input.device_tracker import InputDeviceType, get_last_device, set_last_device

        _, input_handler, _ = game_with_gamepad
        set_last_device(InputDeviceType.GAMEPAD)
        key = tcod.event.KeyDown(
            scancode=tcod.event.Scancode.W,
            sym=tcod.event.KeySym(ord("w")),
            mod=tcod.event.Modifier.NONE,
        )
        input_handler.handle_keydown(key)
        assert get_last_device() == InputDeviceType.KEYBOARD
