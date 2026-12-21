"""
Input integration across contexts: modal screens must not leak input into gameplay.

Per-context open/close and cursor checks live in test_input_look_targeting.py,
test_input_gameplay.py and test_look_mode_integration.py.
"""

import pytest

from rsp.input.actions import InputAction
from tests.fixtures.standard_patterns import create_basic_game_environment


@pytest.fixture
def game_engine():
    engine = create_basic_game_environment()
    if engine.dialogue_state.is_active():
        engine.dialogue_state.close()
    engine.enemies.clear()
    px, py = engine.player.x, engine.player.y
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            engine.game_map.walls.discard((px + dx, py + dy))
    return engine


def _state(engine):
    return (engine.player.x, engine.player.y, engine.turn)


@pytest.mark.parametrize("toggle", [InputAction.TOGGLE_INVENTORY, InputAction.TOGGLE_LOOK_MODE])
def test_modal_blocks_movement_and_turns(game_engine, toggle):
    before = _state(game_engine)

    game_engine.input_handler._execute_action(toggle)
    game_engine.input_handler._execute_action(InputAction.MOVE_NORTH)
    game_engine.input_handler._execute_action(InputAction.WAIT)

    if toggle == InputAction.TOGGLE_LOOK_MODE:
        assert game_engine.look_mode is True
    else:
        assert game_engine.show_inventory is True
    assert _state(game_engine) == before


@pytest.mark.parametrize("toggle", [InputAction.TOGGLE_INVENTORY, InputAction.TOGGLE_LOOK_MODE])
def test_open_then_cancel_returns_to_gameplay_unchanged(game_engine, toggle):
    before = _state(game_engine)

    game_engine.input_handler._execute_action(toggle)
    game_engine.input_handler._execute_action(InputAction.CANCEL)

    assert game_engine.show_inventory is False
    assert game_engine.look_mode is False
    assert _state(game_engine) == before

    game_engine.input_handler._execute_action(InputAction.MOVE_NORTH)
    assert (game_engine.player.x, game_engine.player.y) == (before[0], before[1] - 1)


def test_long_mixed_session_ends_in_gameplay(game_engine):
    """Smoke: a long mix of moves, waits and modal toggles leaves a consistent gameplay state."""
    engine = game_engine
    start_turn = engine.turn
    actions = [
        InputAction.MOVE_NORTH,
        InputAction.MOVE_SOUTH,
        InputAction.WAIT,
        InputAction.TOGGLE_INVENTORY,
        InputAction.CANCEL,
        InputAction.TOGGLE_LOOK_MODE,
        InputAction.CANCEL,
    ]

    for i in range(70):
        engine.input_handler._execute_action(actions[i % len(actions)])

    assert engine.show_inventory is False
    assert engine.look_mode is False
    assert engine.targeting_mode is False
    # 3 turn-taking actions per cycle, 10 cycles
    assert engine.turn == start_turn + 30
    assert 0 <= engine.player.x < engine.game_map.width
    assert 0 <= engine.player.y < engine.game_map.height
