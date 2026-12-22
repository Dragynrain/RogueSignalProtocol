"""
Glyph-mode help text must match what the game draws and the keys that are bound
(root CLAUDE.md section 11).

Symbols are compared with GameGlyphs, which the glyph renderer
(src/rsp/rendering/glyphs.py) draws. Keys are compared with the defaults loaded
from default_bindings.json through InputMapper, so a rebind in the JSON or a
glyph change makes these tests fail until help_content.py is updated.
"""

import pytest

from rsp.input.actions import InputAction
from rsp.input.mappings import InputMapper
from rsp.ui.help_content import HelpContent
from rsp.utils.unicode import GameGlyphs

# Help entry name -> the GameGlyphs constant the renderer draws for it
SYMBOL_SOURCES = {
    "Player": "PLAYER",
    "Floor": "FLOOR_EXPLORED",
    "Blind Spot": "BLIND_SPOT",
    "Data Fragment": "STORY_FRAGMENT",
    "Code Patch": "CODE_HACK",
    "Exploit": "EXPLOIT",
    "CPU Node": "CPU_NODE",
    "Cooling Node": "COOLING_NODE",
    "Ghost Node": "GHOST_NODE",
    "CPU Upgrade": "CPU_UPGRADE",
    "Cooling Upgrade": "COOLING_UPGRADE",
    "RAM Upgrade": "RAM_UPGRADE",
}

# Drawn by a literal in rendering/glyphs.py (_render_gateway), not a GameGlyphs constant
LITERAL_SYMBOLS = {"Gateway": ">"}


def _help_symbol_entries():
    entries = (
        HelpContent.get_map_symbols()
        + HelpContent.get_power_ups()
        + HelpContent.get_nodes()
        + HelpContent.get_upgrades()
    )
    return [(glyph, name) for glyph, name, _desc, _color in entries]


@pytest.mark.parametrize("glyph,name", _help_symbol_entries())
def test_help_symbol_matches_rendered_glyph(glyph, name):
    if name == "Walls":
        wall_glyphs = {v for k, v in vars(GameGlyphs).items() if k.startswith("WALL_")}
        assert set(glyph) <= wall_glyphs, f"help wall glyphs {glyph!r} not all drawn as walls"
        return
    if name in LITERAL_SYMBOLS:
        assert glyph == LITERAL_SYMBOLS[name]
        return
    assert name in SYMBOL_SOURCES, f"help symbol '{name}' has no known renderer glyph; add it here"
    assert glyph == getattr(GameGlyphs, SYMBOL_SOURCES[name])


@pytest.fixture(scope="module")
def mapper():
    return InputMapper()


# "screens" entries: help label -> action whose default key the label must be
SCREEN_ACTIONS = {
    "Inventory": InputAction.TOGGLE_INVENTORY,
    "Look Mode": InputAction.TOGGLE_LOOK_MODE,
    "Help": InputAction.TOGGLE_HELP,
    "Lore": InputAction.TOGGLE_LORE_VIEWER,
    "Achievements": InputAction.TOGGLE_ACHIEVEMENTS,
    "Ascension Info": InputAction.TOGGLE_ASCENSION,
    "Menu": InputAction.CANCEL,
    "Confirm/Select": InputAction.CONFIRM,
}


@pytest.mark.parametrize("key,label", HelpContent.get_controls()["screens"])
def test_help_screen_key_is_the_bound_key(mapper, key, label):
    assert label in SCREEN_ACTIONS, f"help entry '{label}' has no action mapping; add it here"
    assert key in mapper.get_default_keys_for_action(SCREEN_ACTIONS[label])


def _movement_entry(label):
    return dict(HelpContent.get_controls()["movement"])[label]


def test_help_wait_keys_are_the_bound_keys(mapper):
    shown = [part.strip() for part in _movement_entry("Wait/Rest").split(" / ")]
    assert sorted(shown) == sorted(mapper.get_default_keys_for_action(InputAction.WAIT))


def test_help_exploit_slot_keys_are_1_to_5(mapper):
    assert _movement_entry("Exploits").startswith("1-5")
    slots = [getattr(InputAction, f"EXPLOIT_SLOT_{n}") for n in range(1, 6)]
    assert [mapper.get_default_keys_for_action(a) for a in slots] == [[str(n)] for n in range(1, 6)]


def test_help_cycle_exploit_keys_are_the_bound_keys(mapper):
    prev_key, next_key = _movement_entry("Cycle Exploits").split(" (")[0].split(" / ")
    assert mapper.get_default_keys_for_action(InputAction.EXPLOIT_CYCLE_PREV) == [prev_key]
    assert mapper.get_default_keys_for_action(InputAction.EXPLOIT_CYCLE_NEXT) == [next_key]


def test_help_inventory_close_keys_are_bound(mapper):
    keys = dict((label, key) for key, label in HelpContent.get_controls()["inventory"])
    close = keys["Close inventory"].split("/")
    assert close[0] in mapper.get_default_keys_for_action(InputAction.TOGGLE_INVENTORY)
    assert close[1] in mapper.get_default_keys_for_action(InputAction.CANCEL)
