"""
Per-frame gamepad polling in core/loop.py.

A held stick or D-pad sends no new events, so the game loop polls every frame:
- _poll_gameplay_gamepad(): movement, look/targeting cursor, help paging and
  achievements scrolling while a game is running
- _poll_menu_gamepad(): D-pad auto-repeat and stick navigation in menus

These tests call the real loop helpers, not a copy of their logic.
"""

from types import SimpleNamespace

import pytest
import tcod.sdl.joystick

from rsp.core import loop
from rsp.core.config import GameConfig
from rsp.input.actions import InputAction, InputContext
from rsp.input.gamepad import GamepadInputHandler
from rsp.input.mappings import InputMapper
from rsp.ui.menu_help_lore import HelpMenu

CB = tcod.sdl.joystick.ControllerButton
SETTLE = GameConfig.ANALOG_SETTLING_PERIOD + 0.005


def _poll_after_settling(game, input_handler, mock_time):
    """First poll starts the settling timer; the second one returns the action."""
    first = loop._poll_gameplay_gamepad(game, input_handler)
    assert first is None, "first poll must only start settling"
    mock_time.advance(SETTLE)
    return loop._poll_gameplay_gamepad(game, input_handler)


class TestGameplayMovementPolling:
    def test_held_left_stick_moves_player(self, game_with_gamepad, mock_time):
        game, input_handler, _ = game_with_gamepad
        input_handler.gamepad_handler.analog_handler.update_left_stick(x=32000, y=0)

        assert _poll_after_settling(game, input_handler, mock_time) == InputAction.MOVE_EAST

    def test_right_stick_does_not_move_player_without_swap(self, game_with_gamepad, mock_time):
        game, input_handler, _ = game_with_gamepad
        input_handler.gamepad_handler.analog_handler.update_right_stick(x=32000, y=0)

        loop._poll_gameplay_gamepad(game, input_handler)
        mock_time.advance(SETTLE)
        assert loop._poll_gameplay_gamepad(game, input_handler) is None

    def test_swap_sticks_moves_with_right_stick_only(
        self, game_with_gamepad, mock_time, monkeypatch
    ):
        game, input_handler, _ = game_with_gamepad
        monkeypatch.setattr(game.settings, "gamepad_swap_sticks", True)
        analog = input_handler.gamepad_handler.analog_handler

        analog.update_left_stick(x=0, y=32000)
        loop._poll_gameplay_gamepad(game, input_handler)
        mock_time.advance(SETTLE)
        assert loop._poll_gameplay_gamepad(game, input_handler) is None, "left stick is look"

        analog.update_left_stick(x=0, y=0)
        analog.update_right_stick(x=0, y=32000)
        assert _poll_after_settling(game, input_handler, mock_time) == InputAction.MOVE_SOUTH

    def test_held_stick_repeats_after_initial_delay(self, game_with_gamepad, mock_time):
        game, input_handler, _ = game_with_gamepad
        input_handler.gamepad_handler.analog_handler.update_left_stick(x=0, y=-32000)

        assert _poll_after_settling(game, input_handler, mock_time) == InputAction.MOVE_NORTH
        assert loop._poll_gameplay_gamepad(game, input_handler) is None
        mock_time.advance(GameConfig.GAMEPLAY_MOVEMENT_INITIAL_DELAY + 0.01)
        assert loop._poll_gameplay_gamepad(game, input_handler) == InputAction.MOVE_NORTH

    def test_disabled_gamepad_does_not_move_player(self, game_with_gamepad, mock_time, monkeypatch):
        """Stick values are stored even when disabled, so the poll itself must check."""
        game, input_handler, _ = game_with_gamepad
        monkeypatch.setattr(game.settings, "gamepad_enabled", False)
        input_handler.gamepad_handler.analog_handler.update_left_stick(x=32000, y=0)

        loop._poll_gameplay_gamepad(game, input_handler)
        mock_time.advance(SETTLE)
        assert loop._poll_gameplay_gamepad(game, input_handler) is None

    def test_stick_held_into_inventory_does_not_move_player(self, game_with_gamepad, mock_time):
        """Inventory reads the stick through its own handler, so the poll must stay quiet."""
        game, input_handler, _ = game_with_gamepad
        input_handler.gamepad_handler.analog_handler.update_left_stick(x=32000, y=0)
        game.show_inventory = True

        loop._poll_gameplay_gamepad(game, input_handler)
        mock_time.advance(GameConfig.GAMEPLAY_MOVEMENT_INITIAL_DELAY + SETTLE)
        assert loop._poll_gameplay_gamepad(game, input_handler) is None


class TestCursorPolling:
    @pytest.mark.parametrize(
        "swap, stick, mode",
        [
            (False, "right", "look_mode"),
            (True, "left", "look_mode"),
            (False, "right", "targeting_mode"),
        ],
    )
    def test_cursor_stick_moves_cursor(
        self, game_with_gamepad, mock_time, monkeypatch, swap, stick, mode
    ):
        game, input_handler, _ = game_with_gamepad
        monkeypatch.setattr(game.settings, "gamepad_swap_sticks", swap)
        setattr(game, mode, True)
        analog = input_handler.gamepad_handler.analog_handler
        getattr(analog, f"update_{stick}_stick")(x=-32000, y=0)

        assert _poll_after_settling(game, input_handler, mock_time) == InputAction.MOVE_WEST

    def test_movement_stick_does_not_move_cursor(self, game_with_gamepad, mock_time):
        game, input_handler, _ = game_with_gamepad
        game.look_mode = True
        input_handler.gamepad_handler.analog_handler.update_left_stick(x=-32000, y=0)

        loop._poll_gameplay_gamepad(game, input_handler)
        mock_time.advance(SETTLE)
        assert loop._poll_gameplay_gamepad(game, input_handler) is None


class TestModalPolling:
    @pytest.mark.parametrize("direction, expected_page", [(32000, 3), (-32000, 1)])
    def test_text_help_menu_pages_with_held_stick(
        self, game_with_gamepad, mock_time, direction, expected_page
    ):
        """Text-mode HelpMenu has no _next_page/_previous_page; paging must still work."""
        game, input_handler, _ = game_with_gamepad
        help_menu = HelpMenu()
        help_menu.current_page = 2
        input_handler.renderer = SimpleNamespace(_get_or_create_help_menu=lambda: help_menu)
        game.show_help = True
        input_handler.gamepad_handler.analog_handler.update_left_stick(x=direction, y=0)

        assert loop._poll_gameplay_gamepad(game, input_handler) is None
        assert help_menu.current_page == expected_page

    def test_achievements_scroll_is_clamped(self, game_with_gamepad, mock_time):
        game, input_handler, _ = game_with_gamepad
        menu = SimpleNamespace(
            scroll_offset=0, max_visible_lines=3, _build_achievement_lines=lambda: [0] * 4
        )
        input_handler.renderer = SimpleNamespace(
            ui_renderer=SimpleNamespace(_achievements_menu=menu)
        )
        game.show_achievements = True
        analog = input_handler.gamepad_handler.analog_handler

        analog.update_left_stick(x=0, y=32000)
        loop._poll_gameplay_gamepad(game, input_handler)
        assert menu.scroll_offset == 1
        analog.update_left_stick(x=0, y=0)
        loop._poll_gameplay_gamepad(game, input_handler)
        analog.update_left_stick(x=0, y=32000)
        loop._poll_gameplay_gamepad(game, input_handler)
        assert menu.scroll_offset == 1, "max scroll is 4 lines - 3 visible"

        analog.update_left_stick(x=0, y=-32000)
        loop._poll_gameplay_gamepad(game, input_handler)
        analog.update_left_stick(x=0, y=0)
        loop._poll_gameplay_gamepad(game, input_handler)
        analog.update_left_stick(x=0, y=-32000)
        loop._poll_gameplay_gamepad(game, input_handler)
        assert menu.scroll_offset == 0


class _StubMenu:
    """Menu with a real gamepad handler that records executed actions."""

    def __init__(self, context):
        self._context = context
        self.gamepad_handler = GamepadInputHandler(InputMapper())
        self.executed = []

    def get_context(self):
        return self._context

    def execute_action(self, action):
        self.executed.append(action)
        return ""


def _press(menu, button):
    event = SimpleNamespace(button=button, pressed=True)
    menu.gamepad_handler.handle_button_event(event, menu.get_context())


@pytest.fixture
def menu_settings():
    from rsp.core.config import GameSettings

    previous = GameSettings.get_instance()
    settings = GameSettings()  # registers itself as the singleton menus read
    settings.gamepad_swap_sticks = False
    yield settings
    GameSettings._instance = previous


class TestMenuPolling:
    def test_held_dpad_repeats_after_initial_delay(self, mock_time, menu_settings):
        menu = _StubMenu(InputContext.MAIN_MENU)
        _press(menu, CB.DPAD_DOWN)

        loop._poll_menu_gamepad(menu, menu_settings)
        assert menu.executed == []
        mock_time.advance(GameConfig.BUTTON_REPEAT_INITIAL_DELAY + 0.01)
        loop._poll_menu_gamepad(menu, menu_settings)
        assert menu.executed == [InputAction.NAVIGATE_DOWN]

    def test_held_dpad_left_repeats_in_controls_menu(self, mock_time, menu_settings):
        """The repeat must use the menu's own context; MAIN_MENU has no D-pad left."""
        menu = _StubMenu(InputContext.CONTROLS_MENU)
        _press(menu, CB.DPAD_LEFT)

        mock_time.advance(GameConfig.BUTTON_REPEAT_INITIAL_DELAY + 0.01)
        loop._poll_menu_gamepad(menu, menu_settings)
        assert menu.executed == [InputAction.NAVIGATE_LEFT]

    @pytest.mark.parametrize("swap, stick", [(False, "left"), (True, "right")])
    def test_held_stick_navigates(self, mock_time, menu_settings, swap, stick):
        menu_settings.gamepad_swap_sticks = swap
        menu = _StubMenu(InputContext.MAIN_MENU)
        analog = menu.gamepad_handler.analog_handler
        other = "right" if stick == "left" else "left"
        getattr(analog, f"update_{other}_stick")(x=0, y=-32000)

        loop._poll_menu_gamepad(menu, menu_settings)
        assert menu.executed == [], "the other stick must be ignored"

        getattr(analog, f"update_{stick}_stick")(x=0, y=32000)
        loop._poll_menu_gamepad(menu, menu_settings)
        assert menu.executed == [InputAction.NAVIGATE_DOWN]

    def test_disabled_gamepad_does_not_navigate(self, mock_time, menu_settings):
        menu_settings.gamepad_enabled = False
        menu = _StubMenu(InputContext.MAIN_MENU)
        menu.gamepad_handler.analog_handler.update_left_stick(x=0, y=32000)

        loop._poll_menu_gamepad(menu, menu_settings)
        assert menu.executed == []

    def test_returns_menu_result(self, mock_time, menu_settings):
        menu = _StubMenu(InputContext.MAIN_MENU)
        menu.execute_action = lambda action: "back"
        menu.gamepad_handler.analog_handler.update_left_stick(x=0, y=32000)

        assert loop._poll_menu_gamepad(menu, menu_settings) == "back"
