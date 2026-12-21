"""
Gameplay input: key and action to movement, wait, and exploit slots.

Movement is checked on cleared floor so every direction must produce its exact delta.
"""

import pytest
import tcod.event

from rsp.input.actions import InputAction
from tests.fixtures.standard_patterns import create_basic_game_environment

ACTION_DELTAS = [
    (InputAction.MOVE_NORTH, 0, -1),
    (InputAction.MOVE_SOUTH, 0, 1),
    (InputAction.MOVE_EAST, 1, 0),
    (InputAction.MOVE_WEST, -1, 0),
    (InputAction.MOVE_NORTHEAST, 1, -1),
    (InputAction.MOVE_NORTHWEST, -1, -1),
    (InputAction.MOVE_SOUTHEAST, 1, 1),
    (InputAction.MOVE_SOUTHWEST, -1, 1),
]

# Default keyboard bindings from default_bindings.json
KEY_DELTAS = [
    (tcod.event.KeySym.W, 0, -1),
    (tcod.event.KeySym.S, 0, 1),
    (tcod.event.KeySym.D, 1, 0),
    (tcod.event.KeySym.A, -1, 0),
    (tcod.event.KeySym.E, 1, -1),
    (tcod.event.KeySym.Q, -1, -1),
    (tcod.event.KeySym.C, 1, 1),
    (tcod.event.KeySym.Z, -1, 1),
    (tcod.event.KeySym.UP, 0, -1),
    (tcod.event.KeySym.DOWN, 0, 1),
    (tcod.event.KeySym.LEFT, -1, 0),
    (tcod.event.KeySym.RIGHT, 1, 0),
    (tcod.event.KeySym.KP_8, 0, -1),
    (tcod.event.KeySym.KP_9, 1, -1),
    (tcod.event.KeySym.KP_1, -1, 1),
    (tcod.event.KeySym.HOME, -1, -1),
    (tcod.event.KeySym.PAGEDOWN, 1, 1),
]


def key(sym):
    return tcod.event.KeyDown(scancode=0, sym=sym, mod=tcod.event.Modifier.NONE)


@pytest.fixture
def engine():
    """Gameplay engine with the 5x5 around the player cleared of walls, enemies and pickups."""
    eng = create_basic_game_environment()
    if eng.dialogue_state.is_active():
        eng.dialogue_state.close()
    eng.enemies.clear()
    px, py = eng.player.x, eng.player.y
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            eng.game_map.walls.discard((px + dx, py + dy))
    return eng


@pytest.mark.parametrize("action,dx,dy", ACTION_DELTAS, ids=lambda v: getattr(v, "name", v))
def test_action_moves_player_exactly(engine, action, dx, dy):
    x, y = engine.player.x, engine.player.y

    engine.input_handler._execute_action(action)

    assert (engine.player.x, engine.player.y) == (x + dx, y + dy)


@pytest.mark.parametrize("sym,dx,dy", KEY_DELTAS, ids=lambda v: getattr(v, "name", v))
def test_key_moves_player_exactly(engine, sym, dx, dy):
    x, y = engine.player.x, engine.player.y
    turn = engine.turn

    assert engine.input_handler.handle_keydown(key(sym)) is True

    assert (engine.player.x, engine.player.y) == (x + dx, y + dy)
    assert engine.turn == turn + 1


def test_wall_blocks_movement(engine):
    x, y = engine.player.x, engine.player.y
    engine.game_map.walls.add((x, y - 1))

    engine.input_handler.handle_keydown(key(tcod.event.KeySym.W))

    assert (engine.player.x, engine.player.y) == (x, y)


def test_wait_action_advances_one_turn(engine):
    turn = engine.turn

    engine.input_handler._execute_action(InputAction.WAIT)

    assert engine.turn == turn + 1


@pytest.mark.parametrize(
    "sym", [tcod.event.KeySym.PERIOD, tcod.event.KeySym.KP_5, tcod.event.KeySym.SPACE]
)
def test_wait_keys_advance_one_turn_without_moving(engine, sym):
    x, y = engine.player.x, engine.player.y
    turn = engine.turn

    engine.input_handler.handle_keydown(key(sym))

    assert engine.turn == turn + 1
    assert (engine.player.x, engine.player.y) == (x, y)


def test_empty_exploit_slot_does_nothing(engine):
    engine.player.inventory_manager.equipped_exploits.clear()
    x, y = engine.player.x, engine.player.y
    turn = engine.turn

    for sym in (tcod.event.KeySym.N1, tcod.event.KeySym.N3):
        assert engine.input_handler.handle_keydown(key(sym)) is True

    assert engine.turn == turn
    assert (engine.player.x, engine.player.y) == (x, y)
    assert engine.targeting_mode is False


def test_bracket_keys_cycle_selected_exploit_without_using_a_turn(engine):
    from rsp.combat.inventory import ExploitItem
    from rsp.core.data import GameData

    inv = engine.player.inventory_manager
    inv.equipped_exploits.clear()
    for k in ("code_injection", "buffer_overflow", "system_hop"):
        item = ExploitItem(k, GameData.EXPLOITS[k])
        inv.add_item(item)
        inv.equip_exploit(item)
    engine.selected_exploit_index = 0
    turn = engine.turn

    engine.input_handler.handle_keydown(key(tcod.event.KeySym.RIGHTBRACKET))
    engine.input_handler.handle_keydown(key(tcod.event.KeySym.RIGHTBRACKET))
    assert engine.selected_exploit_index == 2

    engine.input_handler.handle_keydown(key(tcod.event.KeySym.RIGHTBRACKET))
    assert engine.selected_exploit_index == 0  # wraps

    engine.input_handler.handle_keydown(key(tcod.event.KeySym.LEFTBRACKET))
    assert engine.selected_exploit_index == 2
    assert engine.turn == turn


def test_unbound_key_is_consumed_and_does_nothing(engine):
    x, y = engine.player.x, engine.player.y
    turn = engine.turn

    assert engine.input_handler.handle_keydown(key(tcod.event.KeySym.F7)) is True

    assert (engine.player.x, engine.player.y, engine.turn) == (x, y, turn)
