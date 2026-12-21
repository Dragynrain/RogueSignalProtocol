#!/usr/bin/env python3
"""
Gamepad input for dialogues (DialogueInputManager.handle_dialogue_gamepad_input).

Uses the real InputMapper with default_bindings.json, where the DIALOGUE context maps
A = CONFIRM, B = CANCEL and X = DIALOGUE_SKIP_WARNING.
"""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from tcod.sdl.joystick import ControllerButton

from rsp.input.dialogue import DialogueInputManager
from rsp.input.mappings import InputMapper
from rsp.ui.dialogue import (
    DialogueState,
    create_death_dialogue,
    create_gateway_dialogue,
    create_inventory_attack_dialogue,
    create_overclock_warning_dialogue,
)

A = ControllerButton.A
B = ControllerButton.B
X = ControllerButton.X


@pytest.fixture(scope="module")
def input_mapper():
    return InputMapper()


@pytest.fixture
def game(input_mapper):
    settings = Mock()
    settings.dialogue_preferences = {}
    return SimpleNamespace(
        dialogue_state=DialogueState(settings),
        settings=settings,
        get_input_mapper=lambda: input_mapper,
        message_log=Mock(),
        sound_manager=Mock(),
        next_level=Mock(),
        exploit_system=Mock(),
        player=SimpleNamespace(position=(1, 1)),
        cursor_position=None,
        overclock_exploit="buffer_overflow",
        overclock_confirmation=False,
        show_inventory=True,
    )


def press(button, pressed=True):
    return SimpleNamespace(button=button, pressed=pressed)


def test_a_confirms_yes_no_dialogue(game):
    game.dialogue_state.show(create_gateway_dialogue())

    assert DialogueInputManager(game).handle_dialogue_gamepad_input(press(A)) is True

    game.next_level.assert_called_once()
    assert not game.dialogue_state.is_active()


def test_a_dismisses_single_button_death_dialogue_and_exits(game):
    game.dialogue_state.show(create_death_dialogue())

    should_continue = DialogueInputManager(game).handle_dialogue_gamepad_input(press(A))

    assert should_continue is False  # death returns to the main menu
    assert not game.dialogue_state.is_active()


def test_b_cancels_overclock_warning(game):
    game.dialogue_state.show(create_overclock_warning_dialogue("Buffer Overflow", 10, 10, 50, 100))

    assert DialogueInputManager(game).handle_dialogue_gamepad_input(press(B)) is True

    assert game.overclock_exploit is None
    assert game.overclock_confirmation is False
    game.exploit_system.execute_exploit.assert_not_called()
    assert not game.dialogue_state.is_active()


def test_b_dismisses_dialogue_without_cancel_option(game):
    game.dialogue_state.show(create_inventory_attack_dialogue())  # only ESC is valid

    assert DialogueInputManager(game).handle_dialogue_gamepad_input(press(B)) is True

    assert game.show_inventory is False
    assert not game.dialogue_state.is_active()


def test_x_disables_overclock_warning_and_still_executes(game):
    game.dialogue_state.show(create_overclock_warning_dialogue("Buffer Overflow", 10, 10, 50, 100))

    DialogueInputManager(game).handle_dialogue_gamepad_input(press(X))

    assert game.settings.dialogue_preferences["show_overclock_warning"] is False
    assert game.overclock_confirmation is True
    game.exploit_system.execute_exploit.assert_called_once_with("buffer_overflow", (1, 1))
    assert not game.dialogue_state.is_active()


def test_x_ignored_on_dialogue_without_dont_show_option(game):
    dialogue = create_gateway_dialogue()
    game.dialogue_state.show(dialogue)

    assert DialogueInputManager(game).handle_dialogue_gamepad_input(press(X)) is True

    assert game.dialogue_state.get_active() is dialogue  # consumed, nothing else happens
    game.next_level.assert_not_called()


def test_button_release_does_nothing(game):
    dialogue = create_gateway_dialogue()
    game.dialogue_state.show(dialogue)

    assert DialogueInputManager(game).handle_dialogue_gamepad_input(press(A, pressed=False)) is True

    assert game.dialogue_state.get_active() is dialogue
    game.next_level.assert_not_called()


def test_no_active_dialogue_returns_true(game):
    assert DialogueInputManager(game).handle_dialogue_gamepad_input(press(A)) is True
    game.next_level.assert_not_called()


def test_b_dismisses_dialogue_with_neither_cancel_nor_escape(game):
    """B always dismisses: the death dialogue has only SPACE/ENTER keys."""
    game.dialogue_state.show(create_death_dialogue())

    assert DialogueInputManager(game).handle_dialogue_gamepad_input(press(B)) is False
    assert not game.dialogue_state.is_active()
