"""
Mixed gamepad and keyboard input.

Many players switch between a controller and the keyboard mid-session. Both devices
drive the same game state, so an action from one must build on the result of the
other. Each test checks the resulting state, not just that the event was handled.

Uses the game_with_gamepad fixture from tests/conftest.py.
"""

import tcod.event
import tcod.sdl.joystick

CB = tcod.sdl.joystick.ControllerButton

THREE = ["buffer_overflow", "system_crash", "code_injection"]


def _button(input_handler, button):
    event = tcod.event.ControllerButton(
        type="CONTROLLERBUTTONDOWN", which=0, button=button, pressed=True
    )
    return input_handler.handle_controller_button(event)


def _key(input_handler, sym, scancode):
    event = tcod.event.KeyDown(scancode=scancode, sym=sym, mod=tcod.event.Modifier.NONE)
    return input_handler.handle_keydown(event)


def _open_spot(game):
    """Find a direction the player can step into and back from (floor both ways)."""
    px, py = game.player.x, game.player.y
    walls = game.game_map.walls
    enemies = {(e.x, e.y) for e in game.enemies}
    for dy in (-1, 1):
        if (px, py + dy) not in walls and (px, py + dy) not in enemies:
            return dy
    return None


def test_dpad_then_arrow_key_share_inventory_selection(game_with_gamepad):
    game, input_handler, _ = game_with_gamepad
    game.player.inventory_manager.equipped_exploits = list(THREE)
    game.show_inventory = True
    game.inventory_selection = 0

    _button(input_handler, CB.DPAD_DOWN)
    assert game.inventory_selection == 1
    _key(input_handler, tcod.event.KeySym.DOWN, tcod.event.Scancode.DOWN)
    assert game.inventory_selection == 2
    _button(input_handler, CB.DPAD_UP)
    assert game.inventory_selection == 1


def test_keyboard_move_then_dpad_move(game_with_gamepad):
    game, input_handler, _ = game_with_gamepad
    dy = _open_spot(game)
    assert dy is not None, "test map should leave the player a free vertical step"
    start = (game.player.x, game.player.y)
    turn = game.turn

    if dy < 0:
        _key(input_handler, tcod.event.KeySym(ord("w")), tcod.event.Scancode.W)
        back = CB.DPAD_DOWN
    else:
        _key(input_handler, tcod.event.KeySym(ord("s")), tcod.event.Scancode.S)
        back = CB.DPAD_UP
    assert (game.player.x, game.player.y) == (start[0], start[1] + dy)

    _button(input_handler, back)
    assert (game.player.x, game.player.y) == start
    assert game.turn == turn + 2


def test_gamepad_navigation_then_escape_closes_inventory(game_with_gamepad):
    game, input_handler, _ = game_with_gamepad
    game.show_inventory = True

    _button(input_handler, CB.DPAD_DOWN)
    assert game.show_inventory
    _key(input_handler, tcod.event.KeySym.ESCAPE, tcod.event.Scancode.ESCAPE)
    assert not game.show_inventory


def test_y_button_opens_inventory_after_keyboard_play(game_with_gamepad):
    game, input_handler, _ = game_with_gamepad
    _key(input_handler, tcod.event.KeySym(ord("w")), tcod.event.Scancode.W)
    assert not game.show_inventory

    assert _button(input_handler, CB.Y) is True
    assert game.show_inventory
