#!/usr/bin/env python3
"""
Edge case tests for input handling: transitions, priority, rapid input, boundaries.

These tests cover scenarios not tested by individual screen test files:
- TestScreenTransitions: Multi-screen navigation flows
- TestMultiStepWorkflows: Complete feature workflows
- TestInputPriority: Input type precedence
- TestRapidInput: Stress testing rapid inputs
- TestBoundaryConditions: Edge cases and wraparound
- TestSimultaneousInputs: Multiple input types at once
- TestInputBuffering: Frame-level input handling
"""

import pytest
import tcod.console
import tcod.event
import tcod.sdl.joystick


class TestScreenTransitions:
    """Test screen transitions and state preservation."""

    @pytest.fixture
    def gameplay_with_menus_setup(self):
        """Setup game environment for testing menu transitions."""
        from tests.fixtures.standard_patterns import create_basic_game_environment

        engine = create_basic_game_environment()

        # Dismiss any active dialogues
        if engine.dialogue_state.is_active():
            engine.dialogue_state.close()

        yield engine

    def test_inventory_open_and_close_preserves_game_state(self, gameplay_with_menus_setup):
        """Opening and closing inventory preserves player position and game state."""
        engine = gameplay_with_menus_setup

        from rsp.input.handler import InputHandler

        handler = InputHandler(engine, None)

        # Record initial state
        initial_pos = (engine.player.x, engine.player.y)
        initial_cpu = engine.player.cpu

        # Open inventory with 'i' key
        # Use KeySym(ord('i')) for cross-platform compatibility (KeySym.i doesn't exist on Linux)
        i_event = tcod.event.KeyDown(
            scancode=tcod.event.Scancode.I,
            sym=tcod.event.KeySym(ord("i")),
            mod=tcod.event.Modifier.NONE,
        )
        handler.handle_keydown(i_event)

        # Verify inventory opened
        assert engine.show_inventory

        # Close inventory with ESC
        esc_event = tcod.event.KeyDown(
            scancode=tcod.event.Scancode.ESCAPE,
            sym=tcod.event.KeySym.ESCAPE,
            mod=tcod.event.Modifier.NONE,
        )
        handler.handle_keydown(esc_event)

        # Verify inventory closed
        assert not engine.show_inventory

        # Verify state preserved
        assert (engine.player.x, engine.player.y) == initial_pos
        assert engine.player.cpu == initial_cpu


class TestInputPriority:
    """Test input priority and conflict resolution."""

    @pytest.fixture
    def main_menu_for_priority_test(self):
        """Setup main menu for priority testing."""
        from rsp.ui.menu_main import MainMenu

        menu = MainMenu()
        console = tcod.console.Console(80, 50, order="F")
        yield menu, console

    def test_keyboard_takes_priority_over_gamepad_in_menus(self, main_menu_for_priority_test):
        """When both keyboard and gamepad input occur, last input wins."""
        menu, console = main_menu_for_priority_test

        initial_selection = menu.selected_option

        # Press keyboard DOWN
        kb_event = tcod.event.KeyDown(
            scancode=tcod.event.Scancode.DOWN,
            sym=tcod.event.KeySym.DOWN,
            mod=tcod.event.Modifier.NONE,
        )
        menu.handle_input(kb_event)

        kb_selection = menu.selected_option

        # Then press gamepad DOWN
        gp_event = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN",
            which=0,
            button=tcod.sdl.joystick.ControllerButton.DPAD_DOWN,
            pressed=True,
        )
        menu.handle_input(gp_event)

        # Both should have moved selection
        assert menu.selected_option != initial_selection
        assert menu.selected_option == (kb_selection + 1) % len(menu.options)

    @pytest.mark.parametrize(
        "event",
        [
            tcod.event.KeyDown(
                scancode=tcod.event.Scancode.ESCAPE,
                sym=tcod.event.KeySym.ESCAPE,
                mod=tcod.event.Modifier.NONE,
            ),
            tcod.event.ControllerButton(
                type="CONTROLLERBUTTONDOWN",
                which=0,
                button=tcod.sdl.joystick.ControllerButton.B,
                pressed=True,
            ),
        ],
        ids=["esc", "b_button"],
    )
    def test_escape_and_b_both_dismiss_warning(self, main_menu_for_priority_test, event):
        """ESC key and B button both cancel the new-game warning."""
        menu, console = main_menu_for_priority_test
        menu.show_warning = True

        result = menu.handle_input(event)

        assert menu.show_warning is False
        assert result == ""


class TestRapidInput:
    """Test rapid input edge cases."""

    @pytest.fixture
    def main_menu_rapid_test(self):
        """Setup main menu for rapid input testing."""
        from rsp.ui.menu_main import MainMenu

        menu = MainMenu()
        console = tcod.console.Console(80, 50, order="F")
        yield menu, console

    def test_rapid_keyboard_navigation(self, main_menu_rapid_test):
        """Rapidly pressing navigation keys doesn't skip or corrupt state."""
        menu, console = main_menu_rapid_test

        initial_selection = menu.selected_option

        # Press DOWN 10 times rapidly
        down_event = tcod.event.KeyDown(
            scancode=tcod.event.Scancode.DOWN,
            sym=tcod.event.KeySym.DOWN,
            mod=tcod.event.Modifier.NONE,
        )

        for _ in range(10):
            menu.handle_input(down_event)

        # Should have moved exactly 10 positions (with wraparound)
        expected_selection = (initial_selection + 10) % len(menu.options)
        assert menu.selected_option == expected_selection

    def test_rapid_direction_changes(self, main_menu_rapid_test):
        """Rapidly alternating between UP and DOWN doesn't corrupt state."""
        menu, console = main_menu_rapid_test

        initial_selection = menu.selected_option

        down_event = tcod.event.KeyDown(
            scancode=tcod.event.Scancode.DOWN,
            sym=tcod.event.KeySym.DOWN,
            mod=tcod.event.Modifier.NONE,
        )

        up_event = tcod.event.KeyDown(
            scancode=tcod.event.Scancode.UP, sym=tcod.event.KeySym.UP, mod=tcod.event.Modifier.NONE
        )

        # Alternate DOWN and UP 10 times
        for _ in range(10):
            menu.handle_input(down_event)
            menu.handle_input(up_event)

        # Should end at initial selection (10 downs + 10 ups = net 0)
        assert menu.selected_option == initial_selection

    def test_rapid_gamepad_button_presses(self, main_menu_rapid_test):
        """Rapid gamepad button presses are all processed."""
        menu, console = main_menu_rapid_test

        initial_selection = menu.selected_option

        button_event = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN",
            which=0,
            button=tcod.sdl.joystick.ControllerButton.DPAD_DOWN,
            pressed=True,
        )

        # Press D-pad DOWN 15 times rapidly
        for _ in range(15):
            menu.handle_input(button_event)

        # Should have moved exactly 15 positions
        expected_selection = (initial_selection + 15) % len(menu.options)
        assert menu.selected_option == expected_selection


class TestBoundaryConditions:
    """Test boundary conditions and edge cases."""

    @pytest.fixture
    def achievements_for_boundary_test(self):
        """Setup achievements menu for boundary testing."""
        from rsp.ui.menu_achievements import AchievementsMenu

        menu = AchievementsMenu()
        yield menu

    def test_scrolling_past_bottom_boundary(self, achievements_for_boundary_test):
        """Scrolling past bottom boundary doesn't corrupt scroll_offset."""
        menu = achievements_for_boundary_test

        # Try to scroll way past the bottom
        down_event = tcod.event.KeyDown(
            scancode=tcod.event.Scancode.DOWN,
            sym=tcod.event.KeySym.DOWN,
            mod=tcod.event.Modifier.NONE,
        )

        # Press DOWN 100 times (way more than achievements exist)
        for _ in range(100):
            menu.handle_input(down_event)

        max_offset = len(menu._build_achievement_lines()) - menu.max_visible_lines
        assert max_offset > 0
        assert menu.scroll_offset == max_offset

    def test_scrolling_past_top_boundary(self, achievements_for_boundary_test):
        """Scrolling past top boundary stops at 0."""
        menu = achievements_for_boundary_test

        # Start with some scroll offset
        menu.scroll_offset = 5

        up_event = tcod.event.KeyDown(
            scancode=tcod.event.Scancode.UP, sym=tcod.event.KeySym.UP, mod=tcod.event.Modifier.NONE
        )

        # Press UP many times to try to go negative
        for _ in range(20):
            menu.handle_input(up_event)

        assert menu.scroll_offset == 0

    def test_menu_wraparound_behavior(self):
        """Menu selection wraps around correctly at boundaries."""
        from rsp.ui.menu_main import MainMenu

        menu = MainMenu()

        # Start at first option
        menu.selected_option = 0

        # Press UP - should wrap to last option
        up_event = tcod.event.KeyDown(
            scancode=tcod.event.Scancode.UP, sym=tcod.event.KeySym.UP, mod=tcod.event.Modifier.NONE
        )
        menu.handle_input(up_event)

        # Should be at last option
        assert menu.selected_option == len(menu.options) - 1

        # Press DOWN - should wrap back to first
        down_event = tcod.event.KeyDown(
            scancode=tcod.event.Scancode.DOWN,
            sym=tcod.event.KeySym.DOWN,
            mod=tcod.event.Modifier.NONE,
        )
        menu.handle_input(down_event)

        # Should be at first option
        assert menu.selected_option == 0


class TestSimultaneousInputs:
    """Test simultaneous input from multiple sources."""

    @pytest.fixture
    def main_menu_setup(self):
        """Setup main menu for testing."""
        from rsp.ui.menu_main import MainMenu

        console = tcod.console.Console(80, 50)
        main_menu = MainMenu()
        main_menu.refresh_options(show_continue=False, active_game=None)
        return main_menu, console

    def test_keyboard_and_gamepad_simultaneous(self, main_menu_setup):
        """Keyboard and gamepad inputs at same time - both work."""
        menu, console = main_menu_setup

        initial_selection = menu.selected_option

        # Keyboard DOWN event
        kb_event = tcod.event.KeyDown(
            scancode=tcod.event.Scancode.DOWN,
            sym=tcod.event.KeySym.DOWN,
            mod=tcod.event.Modifier.NONE,
        )

        # Gamepad UP event (conflicting direction)
        gp_event = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN",
            which=0,
            button=tcod.sdl.joystick.ControllerButton.DPAD_UP,
            pressed=True,
        )

        # Process keyboard first, then gamepad
        menu.handle_input(kb_event)
        selection_after_kb = menu.selected_option

        menu.handle_input(gp_event)
        final_selection = menu.selected_option

        # Keyboard moved down
        assert selection_after_kb == (initial_selection + 1) % len(menu.options)
        # Gamepad moved up (relative to keyboard position)
        assert final_selection == (selection_after_kb - 1) % len(menu.options)

    def test_mouse_and_keyboard_simultaneous(self, main_menu_setup):
        """Mouse motion and keyboard navigation work independently."""
        menu, console = main_menu_setup
        from unittest.mock import Mock

        layout = menu._get_menu_layout_params()
        menu_x = layout["menu_x"]

        # Calculate Y position for option 2
        # Base class uses: start_y=21, spacing=2
        # option_index = (tile_y - start_y) // spacing
        # For option 2: tile_y = 21 + (2 * 2) = 25
        option_y = 25
        motion_event = Mock()
        motion_event.type = "MOUSEMOTION"
        tile_mock = Mock()
        tile_mock.x = int(menu_x)
        tile_mock.y = int(option_y)
        motion_event.tile = tile_mock
        motion_event.position = tile_mock  # Also set position for compatibility

        menu.handle_mouse_motion(motion_event)
        assert menu.selected_option == 2

        # Keyboard DOWN should move from current position
        kb_event = tcod.event.KeyDown(
            scancode=tcod.event.Scancode.DOWN,
            sym=tcod.event.KeySym.DOWN,
            mod=tcod.event.Modifier.NONE,
        )
        menu.handle_input(kb_event)
        assert menu.selected_option == 3

    def test_dpad_and_analog_stick_simultaneous(self, main_menu_setup):
        """D-pad and analog stick both provide navigation (both work)."""
        menu, console = main_menu_setup

        initial_selection = menu.selected_option

        # D-pad DOWN
        dpad_event = tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN",
            which=0,
            button=tcod.sdl.joystick.ControllerButton.DPAD_DOWN,
            pressed=True,
        )
        menu.handle_input(dpad_event)
        after_dpad = menu.selected_option

        # Analog stick DOWN
        axis_event = tcod.event.ControllerAxis(
            type="CONTROLLERAXISMOTION",
            which=0,
            axis=tcod.sdl.joystick.ControllerAxis.LEFTY,
            value=32767,  # Max positive = down
        )
        menu.handle_input(axis_event)
        after_stick = menu.selected_option

        # Both should have moved selection
        assert after_dpad == (initial_selection + 1) % len(menu.options)
        assert after_stick == (after_dpad + 1) % len(menu.options)


class TestMultiStepWorkflows:
    """Test complete multi-step user workflows."""

    @pytest.fixture
    def full_game_for_workflows(self):
        """Setup complete game for workflow testing."""
        from tests.fixtures.standard_patterns import create_basic_game_environment

        engine = create_basic_game_environment()

        # Dismiss any active dialogues
        if engine.dialogue_state.is_active():
            engine.dialogue_state.close()

        yield engine

    def test_nested_menu_workflow(self, full_game_for_workflows):
        """Workflow: navigate to Settings with real keys, Enter returns the settings command."""
        from rsp.ui.menu_main import MainMenu

        menu = MainMenu()
        menu.refresh_options(show_continue=False, active_game=None)
        target = menu.options.index("Settings")
        down_event = tcod.event.KeyDown(
            scancode=tcod.event.Scancode.DOWN,
            sym=tcod.event.KeySym.DOWN,
            mod=tcod.event.Modifier.NONE,
        )
        while menu.selected_option != target:
            menu.handle_input(down_event)

        enter_event = tcod.event.KeyDown(
            scancode=tcod.event.Scancode.RETURN,
            sym=tcod.event.KeySym.RETURN,
            mod=tcod.event.Modifier.NONE,
        )
        result = menu.handle_input(enter_event)

        assert result == "settings"
        assert menu.selected_option == target


class TestInputBuffering:
    """Test input buffering and timing behavior."""

    @pytest.fixture
    def engine_for_buffering_test(self):
        """Setup engine for input buffering tests."""
        from tests.fixtures.standard_patterns import create_basic_game_environment

        engine = create_basic_game_environment()

        # Dismiss any active dialogues
        if engine.dialogue_state.is_active():
            engine.dialogue_state.close()

        yield engine

    def test_multiple_inputs_same_frame(self, engine_for_buffering_test):
        """Multiple inputs in same frame are all processed."""
        engine = engine_for_buffering_test
        from rsp.input.handler import InputHandler

        handler = InputHandler(engine, None)
        engine.enemies.clear()
        x, y = engine.player.x, engine.player.y
        for dx in range(1, 4):
            engine.game_map.walls.discard((x + dx, y))

        # Send multiple movement inputs "simultaneously"
        right_event = tcod.event.KeyDown(
            scancode=tcod.event.Scancode.RIGHT,
            sym=tcod.event.KeySym.RIGHT,
            mod=tcod.event.Modifier.NONE,
        )

        # Process 3 inputs in succession (simulating buffering)
        for _ in range(3):
            handler.handle_keydown(right_event)

        assert (engine.player.x, engine.player.y) == (x + 3, y)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
