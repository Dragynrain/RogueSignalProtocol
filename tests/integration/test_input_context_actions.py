"""What InputHandler does with an action or key in each non-gameplay context.

Context priority itself is covered by tests/unit/test_input_context_priority.py.
"""

import pytest
import tcod.event

from rsp.core.engine import GameEngine
from rsp.input.actions import InputAction
from rsp.input.handler import InputHandler
from rsp.systems.achievement_popups import AchievementPopupManager


@pytest.fixture
def engine():
    game = GameEngine(load_save=False)
    game.dialogue_state.close()
    return game


def _key(sym):
    return tcod.event.KeyDown(scancode=0, sym=sym, mod=tcod.event.Modifier.NONE)


def _with_popup(game):
    game.achievement_popup_manager = AchievementPopupManager()
    game.achievement_popup_manager.show_popup("first_blood")


CONSUMING_CONTEXTS = {
    "popup": _with_popup,
    "game_over": lambda g: setattr(g, "game_over", True),
    "settings": lambda g: setattr(g, "show_settings", True),
    "about": lambda g: setattr(g, "show_about", True),
    "lore_viewer": lambda g: setattr(g, "show_lore_viewer", True),
    "achievements": lambda g: setattr(g, "show_achievements", True),
    "ascension": lambda g: setattr(g, "show_ascension", True),
    "main_menu": lambda g: setattr(g, "show_main_menu", True),
}


def test_move_north_moves_player_in_gameplay(engine):
    """Control for the test below: from spawn, MOVE_NORTH really moves the player."""
    handler = InputHandler(engine, renderer=None)
    start = (engine.player.x, engine.player.y)
    handler._execute_action(InputAction.MOVE_NORTH)
    assert (engine.player.x, engine.player.y) == (start[0], start[1] - 1)


@pytest.mark.parametrize("context", CONSUMING_CONTEXTS)
def test_move_north_is_consumed_without_moving_or_taking_a_turn(engine, context):
    CONSUMING_CONTEXTS[context](engine)
    handler = InputHandler(engine, renderer=None)
    start = (engine.player.x, engine.player.y, engine.turn)

    assert handler._execute_action(InputAction.MOVE_NORTH) is True
    assert (engine.player.x, engine.player.y, engine.turn) == start


@pytest.mark.parametrize(
    "flags, action, expected",
    [
        ({"show_settings": True}, InputAction.CANCEL, {"show_settings": False}),
        ({"show_about": True}, InputAction.CANCEL, {"show_about": False}),
        ({"show_achievements": True}, InputAction.CANCEL, {"show_achievements": False}),
        ({"show_ascension": True}, InputAction.CANCEL, {"show_ascension": False}),
        ({"show_ascension": True}, InputAction.TOGGLE_ASCENSION, {"show_ascension": False}),
        (
            {"show_lore_viewer": True, "lore_viewer_mode": "list", "lore_viewer_selection": 2},
            InputAction.CANCEL,
            {"show_lore_viewer": False, "lore_viewer_mode": "list", "lore_viewer_selection": 0},
        ),
        (
            {"show_lore_viewer": True, "lore_viewer_mode": "reading"},
            InputAction.CANCEL,
            {"show_lore_viewer": True, "lore_viewer_mode": "list"},
        ),
    ],
    ids=[
        "settings",
        "about",
        "achievements",
        "ascension",
        "ascension-toggle",
        "lore",
        "lore-reading",
    ],
)
def test_cancel_closes_the_screen(engine, flags, action, expected):
    for name, value in flags.items():
        setattr(engine, name, value)
    handler = InputHandler(engine, renderer=None)

    handler._execute_action(action)

    assert {name: getattr(engine, name) for name in expected} == expected


@pytest.mark.parametrize(
    "action",
    [InputAction.CONFIRM, InputAction.CANCEL, InputAction.MOVE_NORTH, InputAction.TOGGLE_INVENTORY],
)
def test_any_action_dismisses_popup_and_does_nothing_else(engine, action):
    _with_popup(engine)
    handler = InputHandler(engine, renderer=None)
    start = (engine.player.x, engine.player.y, engine.show_inventory)

    assert handler._execute_action(action) is True

    assert not engine.achievement_popup_manager.has_active_popup()
    assert (engine.player.x, engine.player.y, engine.show_inventory) == start


class TestGameOverKeys:
    """handle_keydown on the game-over screen (handler.py: dead or game_over branch)."""

    @pytest.mark.parametrize(
        "sym", [tcod.event.KeySym.RETURN, tcod.event.KeySym.ESCAPE, tcod.event.KeySym.W]
    )
    def test_any_key_exits_to_main_menu(self, engine, sym):
        engine.game_over = True
        handler = InputHandler(engine, renderer=None)
        assert handler.handle_keydown(_key(sym)) is False

    def test_zero_cpu_also_exits(self, engine):
        engine.player.cpu = 0
        handler = InputHandler(engine, renderer=None)
        assert handler.handle_keydown(_key(tcod.event.KeySym.RETURN)) is False

    def test_keys_wait_while_death_dialogue_is_pending(self, engine):
        engine.game_over = True
        engine.pending_death_dialogue = True
        handler = InputHandler(engine, renderer=None)
        start = (engine.player.x, engine.player.y)

        assert handler.handle_keydown(_key(tcod.event.KeySym.W)) is True
        assert (engine.player.x, engine.player.y) == start


class TestRightClickUnderOverlay:
    """Right-click must not close a screen hidden under a dialogue or achievement popup."""

    def _right_click(self):
        return tcod.event.MouseButtonDown((400, 300), (40, 25), tcod.event.MouseButton.RIGHT)

    def test_right_click_during_dialogue_keeps_inventory_open(self, engine):
        engine.show_inventory = True
        engine.dialogue_state.is_active = lambda: True
        handler = InputHandler(engine, renderer=None)

        assert handler.handle_mouse_click(self._right_click()) is True
        assert engine.show_inventory is True

    def test_right_click_dismisses_popup_and_keeps_look_mode(self, engine):
        _with_popup(engine)
        engine.look_mode = True
        handler = InputHandler(engine, renderer=None)

        assert handler.handle_mouse_click(self._right_click()) is True
        assert not engine.achievement_popup_manager.has_active_popup()
        assert engine.look_mode is True
