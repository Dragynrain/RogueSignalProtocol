"""
Phase 3.1: Error Recovery Tests

Tests how gracefully the system handles action execution failures and error scenarios.

Each test checks the game state after the input: position, turn, open
screens and targeting mode, not just that no exception was raised.
"""

from unittest.mock import Mock

import pytest
import tcod.event
import tcod.sdl.joystick

from rsp.core.config import GameSettings
from rsp.core.engine import GameEngine
from rsp.input.handler import InputHandler
from rsp.systems.audio import NullSoundManager

# Shortcuts
CB = tcod.sdl.joystick.ControllerButton


@pytest.fixture
def game_setup():
    """Create game instance for testing."""
    settings = GameSettings()
    settings.graphics_mode = "text"
    sound_manager = NullSoundManager(settings)
    game = GameEngine(settings=settings, sound_manager=sound_manager)

    # Mock controller
    mock_controller = Mock()
    mock_controller.name = "Test Controller"
    mock_controller.instance_id = 0
    controllers = {mock_controller}

    # Create input handler
    input_handler = InputHandler(game, renderer=None, controllers=controllers)

    # Clear starting dialogue
    game.dialogue_state.active_dialogue = None
    game.dialogue_state.dialogue_history = []

    return game, input_handler


def press(input_handler, button):
    """Send one controller button press."""
    event = tcod.event.ControllerButton(
        type="CONTROLLERBUTTONDOWN", which=0, button=button, pressed=True
    )
    return input_handler.handle_controller_button(event)


class TestActionExecutionFailures:
    """Actions the game rejects leave the game state unchanged."""

    def test_unmapped_button_doesnt_crash(self, game_setup):
        """An unmapped button (GUIDE) is ignored: no turn, no movement."""
        game, input_handler = game_setup
        start = (game.player.x, game.player.y)
        start_turn = game.turn

        assert press(input_handler, CB.GUIDE) is None

        assert (game.player.x, game.player.y) == start
        assert game.turn == start_turn

    def test_movement_blocked_by_wall(self, game_setup):
        """D-pad into a wall is refused; D-pad into an open tile moves."""
        game, input_handler = game_setup
        game.enemy_manager.enemies.clear()
        x, y = game.player.x, game.player.y
        game.game_map.walls.add((x + 1, y))
        game.game_map.walls.discard((x - 1, y))

        assert press(input_handler, CB.DPAD_RIGHT) is True
        assert (game.player.x, game.player.y) == (x, y), "player moved into a wall"

        assert press(input_handler, CB.DPAD_LEFT) is True
        assert (game.player.x, game.player.y) == (x - 1, y), "open move was not executed"

    def test_exploit_execution_with_no_target(self, game_setup):
        """Exploit slot 1 with no enemy enters targeting and spends nothing; B cancels it."""
        game, input_handler = game_setup
        game.enemy_manager.enemies.clear()
        game.player.inventory_manager.equipped_exploits = ["buffer_overflow"]
        start_turn, start_cpu, start_heat = game.turn, game.player.cpu, game.player.heat

        assert press(input_handler, CB.X) is True

        assert game.targeting_mode
        assert (game.turn, game.player.cpu, game.player.heat) == (
            start_turn,
            start_cpu,
            start_heat,
        )

        press(input_handler, CB.B)
        assert not game.targeting_mode
        assert game.turn == start_turn

    def test_invalid_inventory_selection(self, game_setup):
        """Confirming an out-of-range inventory slot does nothing."""
        game, input_handler = game_setup
        game.show_inventory = True
        game.inventory_selection = 999
        items_before = list(game.player.inventory_manager.items)
        start_turn = game.turn

        assert press(input_handler, CB.A) is True

        assert game.show_inventory, "inventory closed on an invalid selection"
        assert list(game.player.inventory_manager.items) == items_before
        assert game.turn == start_turn


class TestUserFeedback:
    """Input keeps working after a rejected action."""

    def test_failed_action_doesnt_freeze_input(self, game_setup):
        """After A on an empty inventory, B still closes the inventory."""
        game, input_handler = game_setup
        game.show_inventory = True
        game.inventory_selection = 0

        assert press(input_handler, CB.A) is True
        assert press(input_handler, CB.B) is True

        assert not game.show_inventory


class TestPartialExecutionFailures:
    """Input in unusual states."""

    def test_start_requests_exit_to_menu(self, game_setup):
        """START in gameplay returns False (exit to menu) without spending a turn."""
        game, input_handler = game_setup
        start_turn = game.turn

        assert press(input_handler, CB.START) is False

        assert game.turn == start_turn

    def test_death_during_input_handling(self, game_setup):
        """Once the player is dead, wait and move inputs do not run turns."""
        game, input_handler = game_setup
        game.enemy_manager.enemies.clear()
        game.player.cpu = 0
        game.game_over = True
        start = (game.player.x, game.player.y)
        start_turn = game.turn

        press(input_handler, CB.A)  # WAIT in gameplay
        press(input_handler, CB.DPAD_RIGHT)

        assert game.turn == start_turn
        assert (game.player.x, game.player.y) == start


class TestChainedFailures:
    """Recovering from a bad state."""

    def test_recovery_from_error_state(self, game_setup):
        """Navigating fixes an out-of-range selection, and B still closes the inventory."""
        game, input_handler = game_setup
        game.show_inventory = True
        game.inventory_selection = 999

        press(input_handler, CB.DPAD_DOWN)

        item_count = len(game.player.inventory_manager.items)
        assert 0 <= game.inventory_selection < max(1, item_count)

        assert press(input_handler, CB.B) is True
        assert not game.show_inventory
