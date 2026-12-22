"""
Tests for Phase 2 & 3 integration: Context detection, action execution, and advanced gamepad features.

Tests the full integration flow:
- Context detection (_get_current_context)
- Action execution and delegation (_execute_action)
- Right stick auto-look mode (magnitude > 0.3)
- Right stick cursor control in look/targeting modes
"""

from unittest.mock import Mock

import pytest

from rsp.input.actions import InputAction, InputContext
from rsp.input.analog import AnalogStickHandler


class TestActionExecutionDelegation:
    """Test _execute_action() delegates to correct handlers."""

    def test_gameplay_action_delegates_to_gameplay_handler(self):
        """Test that gameplay actions are delegated to GameplayInputHandler."""
        game = Mock()
        game.dialogue_state = Mock()
        game.dialogue_state.is_active = Mock(return_value=False)
        game.game_over = False
        game.show_inventory = False
        game.look_mode = False
        game.targeting_mode = False
        game.show_settings = False
        game.show_about = False
        game.show_help = False
        game.show_lore_viewer = False
        game.show_achievements = False
        game.show_ascension = False
        game.show_main_menu = False  # Not in main menu
        game.player = Mock()
        game.player.cpu = 100  # Alive

        # Mock achievement popup manager (checked first in _get_current_context)
        game.achievement_popup_manager = Mock()
        game.achievement_popup_manager.has_active_popup = Mock(return_value=False)

        from rsp.input.handler import InputHandler

        handler = InputHandler(game, renderer=None)

        # Mock gameplay handler's execute_action
        handler.gameplay_handler = Mock()
        handler.gameplay_handler.execute_action = Mock(return_value=True)

        # Execute a movement action
        result = handler._execute_action(InputAction.MOVE_NORTH)

        # Should delegate to gameplay handler
        handler.gameplay_handler.execute_action.assert_called_once_with(InputAction.MOVE_NORTH)
        assert result is True

    def test_inventory_action_delegates_to_inventory_handler(self):
        """Test that inventory actions are delegated to InventoryHandler."""
        game = Mock()
        game.dialogue_state = Mock()
        game.dialogue_state.is_active = Mock(return_value=False)
        game.game_over = False
        game.show_inventory = True  # Inventory is open
        game.look_mode = False
        game.targeting_mode = False
        game.player = Mock()
        game.player.cpu = 100  # Alive

        # Mock achievement popup manager (checked first in _get_current_context)
        game.achievement_popup_manager = Mock()
        game.achievement_popup_manager.has_active_popup = Mock(return_value=False)

        from rsp.input.handler import InputHandler

        handler = InputHandler(game, renderer=None)

        # Mock inventory handler's execute_action
        handler.inventory_handler = Mock()
        handler.inventory_handler.execute_action = Mock(return_value=True)

        # Execute a navigation action
        result = handler._execute_action(InputAction.NAVIGATE_UP)

        # Should delegate to inventory handler
        handler.inventory_handler.execute_action.assert_called_once_with(InputAction.NAVIGATE_UP)
        assert result is True

    def test_look_mode_action_delegates_to_look_mode_handler(self):
        """Test that look mode actions are delegated to LookModeInputHandler."""
        game = Mock()
        game.dialogue_state = Mock()
        game.dialogue_state.is_active = Mock(return_value=False)
        game.game_over = False
        game.show_inventory = False
        game.look_mode = True  # Look mode is active
        game.targeting_mode = False
        game.player = Mock()
        game.player.cpu = 100  # Alive

        # Mock achievement popup manager (checked first in _get_current_context)
        game.achievement_popup_manager = Mock()
        game.achievement_popup_manager.has_active_popup = Mock(return_value=False)

        from rsp.input.handler import InputHandler

        handler = InputHandler(game, renderer=None)

        # Mock look mode handler's execute_action
        handler.look_mode_handler = Mock()
        handler.look_mode_handler.execute_action = Mock(return_value=True)

        # Execute a navigation action (cursor movement)
        result = handler._execute_action(InputAction.NAVIGATE_LEFT)

        # Should delegate to look mode handler
        handler.look_mode_handler.execute_action.assert_called_once_with(InputAction.NAVIGATE_LEFT)
        assert result is True


class TestRightStickAutoLook:
    """Test right stick auto-look mode (magnitude > 0.3 enters look mode)."""

    def test_right_stick_magnitude_below_threshold(self):
        """Test that small stick movements have low magnitude."""
        handler = AnalogStickHandler()

        # Set stick to 10% deflection (below auto-look threshold of 0.3)
        handler.update_right_stick(x=3277, y=0)  # ~10% of 32767

        magnitude = handler.get_right_stick_magnitude()

        # Should be low or zero after deadzone
        assert magnitude < 0.2

    def test_right_stick_magnitude_above_threshold(self):
        """Test that large stick movements exceed auto-look threshold."""
        handler = AnalogStickHandler()

        # Set stick to 60% deflection (above auto-look threshold of 0.3)
        handler.update_right_stick(x=19660, y=0)  # ~60% of 32767

        magnitude = handler.get_right_stick_magnitude()

        # Should exceed 0.3 threshold for auto-look
        assert magnitude > 0.3


_CONTEXT_FLAGS = (
    "game_over",
    "targeting_mode",
    "look_mode",
    "show_inventory",
    "show_settings",
    "show_about",
    "show_help",
    "show_lore_viewer",
    "show_achievements",
    "show_ascension",
    "show_main_menu",
)


def _context_for(dialogue=False, cpu=100, **flags):
    """Run InputHandler._get_current_context() on a mock game with the given flags set."""
    from rsp.input.handler import InputHandler

    game = Mock()
    game.dialogue_state.is_active = Mock(return_value=dialogue)
    game.achievement_popup_manager.has_active_popup = Mock(return_value=False)
    game.player.cpu = cpu
    for name in _CONTEXT_FLAGS:
        setattr(game, name, flags.get(name, False))
    return InputHandler(game, renderer=None)._get_current_context()


class TestContextDetection:
    """Priority order of _get_current_context(), which picks the gamepad binding set."""

    @pytest.mark.parametrize(
        "kwargs, expected",
        [
            ({}, InputContext.GAMEPLAY),
            ({"dialogue": True, "show_inventory": True, "show_help": True}, InputContext.DIALOGUE),
            ({"game_over": True, "show_inventory": True}, InputContext.GAME_OVER),
            ({"cpu": 0}, InputContext.GAME_OVER),
            ({"targeting_mode": True, "look_mode": True}, InputContext.TARGETING),
            ({"look_mode": True}, InputContext.LOOK_MODE),
            ({"show_inventory": True, "show_help": True}, InputContext.INVENTORY),
            ({"show_settings": True}, InputContext.SETTINGS_MENU),
            ({"show_help": True}, InputContext.HELP),
            ({"show_achievements": True}, InputContext.ACHIEVEMENTS_SCREEN),
        ],
    )
    def test_context_priority(self, kwargs, expected):
        assert _context_for(**kwargs) == expected


class TestRightStickCursorControl:
    """Right stick drives the look/targeting cursor in all 8 directions after settling."""

    @pytest.mark.parametrize(
        "x, y, expected",
        [
            (30000, 0, (1, 0)),
            (30000, 30000, (1, 1)),
            (0, 30000, (0, 1)),
            (-30000, 30000, (-1, 1)),
            (-30000, 0, (-1, 0)),
            (-30000, -30000, (-1, -1)),
            (0, -30000, (0, -1)),
            (30000, -30000, (1, -1)),
        ],
    )
    def test_right_stick_all_8_directions(self, mock_time, x, y, expected):
        handler = AnalogStickHandler()
        handler.update_right_stick(x=x, y=y)
        assert handler.get_right_stick_movement() is None, "settling"
        mock_time.advance(0.035)
        assert handler.get_right_stick_movement() == expected
