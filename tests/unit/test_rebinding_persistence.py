"""
Remaps made in the controls menus must survive a restart.

Each test rebinds through the menu with real tcod events, then builds a fresh
GameSettings (which reads user_settings.json from the isolated test data dir)
and a fresh InputMapper loaded the way the game loads it at startup.
"""

import os

import pytest
import tcod.event
import tcod.sdl.joystick

from rsp.core.config import GameSettings
from rsp.input.actions import InputAction, InputContext
from rsp.input.mappings import InputMapper
from rsp.ui.menu_controls import GamepadBindingsMenu, KeyboardBindingsMenu


@pytest.fixture(autouse=True)
def _fresh_settings_file():
    """The isolated data dir is shared per worker; do not leak remaps into other tests."""
    path = GameSettings().SETTINGS_FILE
    if os.path.exists(path):
        os.remove(path)
    yield
    if os.path.exists(path):
        os.remove(path)


def _key(sym, mod=tcod.event.Modifier.NONE):
    return tcod.event.KeyDown(scancode=0, sym=sym, mod=mod)


def _reloaded_mapper():
    """Start a new session: read settings from disk, load custom bindings."""
    settings = GameSettings()
    mapper = InputMapper()
    mapper.load_custom_bindings(settings.custom_keyboard_bindings, settings.custom_gamepad_bindings)
    return mapper


def _select(menu, action):
    """Select the row for an action and press Enter to start binding it."""
    for pos, item_index in enumerate(menu.selectable_indices):
        if menu.display_items[item_index].get("action") == action:
            menu.selected_index = pos
            break
    else:
        raise AssertionError(f"{action} not in menu")
    menu.handle_input(_key(tcod.event.KeySym.RETURN))
    assert menu.binding_mode is True
    assert menu.binding_action == action


def test_keyboard_remap_persists_after_restart():
    menu = KeyboardBindingsMenu(GameSettings(), InputMapper(), None)
    _select(menu, InputAction.TOGGLE_HELP)
    menu.handle_input(_key(tcod.event.KeySym.T))

    mapper = _reloaded_mapper()
    assert mapper.get_action_for_key(tcod.event.KeySym.T, InputContext.GAMEPLAY, 0) == (
        InputAction.TOGGLE_HELP
    )


def test_keyboard_reset_persists_after_restart():
    mapper = InputMapper()
    menu = KeyboardBindingsMenu(GameSettings(), mapper, None)
    _select(menu, InputAction.TOGGLE_HELP)
    menu.handle_input(_key(tcod.event.KeySym.T))
    assert _reloaded_mapper().has_custom_keyboard_bindings(InputAction.TOGGLE_HELP)

    menu.handle_input(_key(tcod.event.KeySym.R))  # R = reset all to defaults

    reloaded = _reloaded_mapper()
    assert not reloaded.has_custom_keyboard_bindings(InputAction.TOGGLE_HELP)
    assert reloaded.get_action_for_key(tcod.event.KeySym.T, InputContext.GAMEPLAY, 0) != (
        InputAction.TOGGLE_HELP
    )


def test_gamepad_remap_persists_after_restart():
    # MISC1 has no short display name, so it is saved as "Btn15". Loading used to drop it.

    CB = tcod.sdl.joystick.ControllerButton
    menu = GamepadBindingsMenu(GameSettings(), InputMapper(), None)
    _select(menu, InputAction.TOGGLE_LORE_VIEWER)
    menu.handle_input(
        tcod.event.ControllerButton(
            type="CONTROLLERBUTTONDOWN", which=0, button=CB.MISC1, pressed=True
        )
    )

    mapper = _reloaded_mapper()
    assert mapper.get_action_for_gamepad_button(CB.MISC1, InputContext.GAMEPLAY) == (
        InputAction.TOGGLE_LORE_VIEWER
    )
