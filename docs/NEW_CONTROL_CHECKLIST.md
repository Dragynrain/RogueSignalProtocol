# New Control Binding Checklist

Every time you add or change a control binding, check all of these places.

## Code (Required)
- [ ] **default_bindings.json** (repo root) - Default keyboard and gamepad bindings. Loaded by `src/rsp/input/mappings.py`; the game will not start without it.
- [ ] **src/rsp/input/mappings.py** - Only if the binding needs new mapping logic
- [ ] **src/rsp/input/actions.py** - Add an `InputAction` enum value if needed
- [ ] **src/rsp/input/gameplay.py** / **src/rsp/input/modals.py** - Handle the action
- [ ] **src/rsp/ui/menu_controls.py** - Remapping screen, if the action should be remappable

## Documentation (Required)
- [ ] **src/rsp/ui/help_content.py** - In-game help text (players see this first)
- [ ] **README.txt** - Player-facing controls section (bundled with the download)
- [ ] **docs/wiki/Keybindings.md** - Wiki keybindings page
  - Add to the right section (Movement, Core Actions, Gamepad Controls, etc.)
  - Update the Quick Reference if it is a common control

## Tests (Recommended)
- [ ] **tests/integration/test_input_*.py** - Integration test for the control
- [ ] **tests/unit/test_input_*.py** - Unit test if the logic is complex (bindings: `test_input_mappings_json.py`, `test_input_mapper_bindings.py`)

## Optional (Context-Dependent)
- [ ] **README.md** - Only for a major feature
- [ ] **docs/ROADMAP.md** - If it was a planned feature
- [ ] **.claude/gamepad.md** - Gamepad implementation notes, if gamepad-related

---

## Templates

### In docs/wiki/Keybindings.md
```markdown
| **Key** | Action Name | Description |
```

### In README.txt (CONTROLS section)
```
  Key       - Description of action
```

For `src/rsp/ui/help_content.py`, copy the format of a neighbouring entry in the same section.

---

## Why This Matters

Players find controls in three places:
1. **In-game help (?)** - Most common
2. **README.txt** - Bundled with the game
3. **Wiki** - Online reference

If one of them is out of date, players get conflicting instructions. In glyph mode the help text must match the symbols shown in game exactly.
