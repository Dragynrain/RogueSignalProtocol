"""Every name in default_bindings.json must resolve, and a typo must stop the game loading.

Root CLAUDE.md section 2: default_bindings.json is fail-fast config, so a misspelled key,
button, axis, action or context must raise instead of silently dropping the binding.
"""

import json

import pytest

from rsp.input.mappings import InputMapper

VALID_KEYBOARD = {"W": "MOVE_NORTH"}
VALID_GAMEPAD = {
    "buttons": {"GAMEPLAY": {"A": "WAIT"}},
    "axes": {"GAMEPLAY": {"LEFTX": "MOVE_EAST"}},
}


def _write(tmp_path, monkeypatch, keyboard=None, gamepad=None):
    path = tmp_path / "bindings.json"
    data = {
        "keyboard": VALID_KEYBOARD if keyboard is None else keyboard,
        "gamepad": VALID_GAMEPAD if gamepad is None else gamepad,
    }
    path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr("rsp.input.mappings.DEFAULT_BINDINGS_PATH", str(path))


def test_shipped_defaults_load_every_entry():
    """Each entry in the real file ends up in the mapper (none dropped)."""
    with open("default_bindings.json", encoding="utf-8") as f:
        data = json.load(f)
    mapper = InputMapper()

    keyboard = [k for k in data["keyboard"] if not k.startswith("_")]
    assert len(mapper._default_keyboard_map) == len(keyboard)

    buttons = sum(len(v) for v in data["gamepad"]["buttons"].values())
    axes = sum(len(v) for v in data["gamepad"]["axes"].values())
    assert len(mapper._default_gamepad_button_map) == buttons
    assert len(mapper._default_gamepad_axis_map) == axes


@pytest.mark.parametrize(
    "keyboard, gamepad",
    [
        ({"PAGEDWON": "MOVE_SOUTHEAST"}, None),
        ({"W": "MOVE_NORTHH"}, None),
        (None, {"buttons": {"GAMEPLAY": {"AA": "WAIT"}}, "axes": {}}),
        (None, {"buttons": {"GAMEPLY": {"A": "WAIT"}}, "axes": {}}),
        (None, {"buttons": {}, "axes": {"GAMEPLAY": {"LEFTXX": "MOVE_EAST"}}}),
        (None, {"buttons": {}, "axes": {"GAMEPLAY": {"LEFTX": "MOVE_EASTT"}}}),
    ],
    ids=["key", "key-action", "button", "button-context", "axis", "axis-action"],
)
def test_typo_in_defaults_raises(tmp_path, monkeypatch, keyboard, gamepad):
    _write(tmp_path, monkeypatch, keyboard, gamepad)
    with pytest.raises(ValueError):
        InputMapper()
