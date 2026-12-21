"""InputHandler._get_current_context priority table (handler.py).

One row per rung of the priority chain. Each row turns on its own flag plus every flag
below it, so the row passes only if that rung wins over all lower ones.
"""

from unittest.mock import Mock

import pytest

from rsp.input.actions import InputContext
from rsp.input.handler import InputHandler

# Highest priority first. (flag name, value that activates it, expected context)
CHAIN = [
    ("popup", True, InputContext.ACHIEVEMENT_POPUP),
    ("dialogue", True, InputContext.DIALOGUE),
    ("game_over", True, InputContext.GAME_OVER),
    ("targeting_mode", True, InputContext.TARGETING),
    ("look_mode", True, InputContext.LOOK_MODE),
    ("show_inventory", True, InputContext.INVENTORY),
    ("show_settings", True, InputContext.SETTINGS_MENU),
    ("show_about", True, InputContext.ABOUT_MENU),
    ("show_help", True, InputContext.HELP),
    ("show_lore_viewer", True, InputContext.LORE_VIEWER),
    ("show_achievements", True, InputContext.ACHIEVEMENTS_SCREEN),
    ("show_ascension", True, InputContext.ASCENSION_MENU),
    ("show_main_menu", True, InputContext.MAIN_MENU),
]


def _game(active: set[str], cpu: int = 100):
    game = Mock()
    game.player = Mock()
    game.player.cpu = cpu
    game.achievement_popup_manager = Mock()
    game.achievement_popup_manager.has_active_popup = Mock(return_value="popup" in active)
    game.dialogue_state = Mock()
    game.dialogue_state.is_active = Mock(return_value="dialogue" in active)
    for name, _, _ in CHAIN:
        if name not in ("popup", "dialogue"):
            setattr(game, name, name in active)
    return game


@pytest.mark.parametrize("rung", range(len(CHAIN)), ids=[expected.name for _, _, expected in CHAIN])
def test_each_context_beats_everything_below_it(rung):
    active = {name for name, _, _ in CHAIN[rung:]}
    handler = InputHandler(_game(active), renderer=None)
    assert handler._get_current_context() == CHAIN[rung][2]


def test_nothing_active_is_gameplay():
    handler = InputHandler(_game(set()), renderer=None)
    assert handler._get_current_context() == InputContext.GAMEPLAY


def test_zero_cpu_counts_as_game_over_without_the_flag():
    handler = InputHandler(_game({"show_inventory", "show_main_menu"}, cpu=0), renderer=None)
    assert handler._get_current_context() == InputContext.GAME_OVER
