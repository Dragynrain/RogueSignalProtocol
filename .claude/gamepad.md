# Gamepad Input

## Rules

1. **Never call `tcod.sdl.joystick.get_controllers()` during gameplay** - it returns empty. Use the pre-stored `input_handler.gamepad_handler.controllers`. Calling it is fine in the main menu loop and at startup (`main()` in `src/rsp/core/loop.py`).
2. **Actions are `InputAction` enum values.** Compare `if action == InputAction.NAVIGATE_UP:` or `action in (...)`, not `.action_type`.
3. **Pass the renderer:** `InputHandler(game, renderer=..., controllers=...)`. Help-screen input needs `self.renderer`; with `renderer=None` (headless tests) help only handles close.
4. **New modal screens must be added to both polling branches** in `main()` (see Polling below), or the stick will move the player while the modal is open.

## Files

| File | Contents |
|------|----------|
| `src/rsp/input/actions.py` | `InputAction`, `InputContext` |
| `src/rsp/input/mappings.py` | `InputMapper`, button/key bindings |
| `src/rsp/input/base.py` | `BaseInputHandler` (`handle_input(event)` maps to an action and calls the subclass's `execute_action(action)`) |
| `src/rsp/input/gamepad.py` | `GamepadInputHandler`: controllers, button auto-repeat, `_delta_to_movement_action` |
| `src/rsp/input/analog.py` | `AnalogStickHandler`: deadzone, threshold, settling, direction locking, stick repeat |
| `src/rsp/input/handler.py` | `InputHandler`: context detection, routing, `_execute_action` |
| `src/rsp/input/gameplay.py`, `modals.py` | Gameplay and modal (inventory, look, targeting) handlers |
| `src/rsp/core/loop.py` | `handle_menu_navigation()` (main menu loop only) and `main()` (in-game loop and stick polling) |

## Context priority

`InputHandler._get_current_context()` (`src/rsp/input/handler.py`) checks, in order: achievement popup, dialogue, game over, targeting, look mode, inventory, settings, about, help, lore viewer, achievements, ascension, main menu, else gameplay. Targeting and look mode win over inventory.

## Button auto-repeat (D-pad / face buttons)

`GamepadInputHandler` tracks `button_held`, `button_held_since`, `button_last_repeat_time`. `get_button_repeat_action(context)` returns the held button's action once the initial delay has passed, then at the repeat rate. `InputContext.ACHIEVEMENTS_SCREEN` uses the fast rate.

It is called from the main menu loop (`handle_menu_navigation()`), which then runs `current_menu.execute_action(repeat_action)`. Button-up events clear the held state.

Timings: `game_rules.json` `input.button_repeat_initial_delay`, `input.button_repeat_rate`, `input.button_repeat_rate_fast` (loaded into `GameConfig.BUTTON_REPEAT_*` in `src/rsp/core/config.py`). Menu stick, cursor and gameplay stick repeat use `input.menu_navigation_*`, `input.cursor_movement_*`, `input.gameplay_movement_*`. Read the values there; do not copy them into code.

## Analog stick

- Threshold: `game_rules.json` `input.gamepad_analog_threshold` (look mode: `input.gamepad_look_mode_threshold`; triggers: `input.gamepad_trigger_threshold`). User settings can override deadzone/threshold.
- Gameplay movement waits `GameConfig.ANALOG_SETTLING_PERIOD` for the stick to settle, then, if `settings.gamepad_direction_locking` is on, locks the direction until the stick is released.
- Menu stick movement (`get_left_stick_movement_menu()` / `get_right_stick_movement_menu()`) is 4-way with time-based repeat.

## In-game polling (`_poll_gameplay_gamepad()` in `src/rsp/core/loop.py`)

Each frame, even with no new events, `main()` calls `_poll_gameplay_gamepad(game, input_handler)`, which polls `input_handler.gamepad_handler.analog_handler` and returns the action to run. It returns None when the gamepad is disabled in settings (stick values are stored even then). `settings.gamepad_swap_sticks` swaps which stick does what. Menus use `_poll_menu_gamepad(current_menu, settings)` from `handle_menu_navigation()`, which takes the repeat context from `current_menu.get_context()`. Tests: `tests/integration/test_loop_gamepad_polling.py`.

1. **Gameplay movement** when none of `show_inventory`, `look_mode`, `targeting_mode`, `show_achievements`, `show_ascension`, `show_help` is set: `get_left_stick_movement_gameplay(game.turn)` (right stick if swapped), converted with `gamepad_handler._delta_to_movement_action(dx, dy)`.
2. **Modal scrolling** when `show_achievements`, `show_ascension` or `show_help`: `get_left_stick_movement_menu()` (right if swapped). Achievements change `scroll_offset` on the UI renderer's `_achievements_menu`; help calls `navigate_left()` / `navigate_right()` on `renderer._get_or_create_help_menu()` (both help menus have them). Inventory is not here: it is handled by events in `InventoryInputHandler` to avoid double moves.
3. **Look / targeting cursor**: `get_right_stick_movement()` (left if swapped), converted with `_delta_to_movement_action`.

Any resulting action goes through `input_handler._execute_action(action)`.

## Help screen input

In game, `InputHandler` sends raw help-screen events to `renderer.ui_renderer.handle_help_input(event, help_menu)`, which calls the menu's `handle_input(event)` (from `BaseInputHandler`), which calls its `execute_action`. `_execute_action` does nothing for `InputContext.HELP`. `GraphicalHelpMenu` has `_next_page()` / `_previous_page()`; `HelpMenu` has `_navigate_page(direction)`. Check with `hasattr` before calling.

## Building controller events in tests

```python
tcod.event.ControllerButton("CONTROLLERBUTTONDOWN", 0, tcod.sdl.joystick.ControllerButton.DPAD_UP, True)
tcod.event.ControllerAxis("CONTROLLERAXISMOTION", 0, tcod.sdl.joystick.ControllerAxis.LEFTY, 32767)
```

Arguments are `(type, which, button|axis, pressed|value)`. Stick axes range -32768 to 32767, triggers 0 to 32767; use full deflection in tests. Helpers: `InputTestHelper`, `AutoRepeatTester`, `MockTime` in `tests/integration/input_test_utils.py`.

## Tests

`tests/unit/test_gamepad_handler.py`, `tests/unit/test_gamepad_integration.py`, `tests/integration/test_gamepad_*.py` (auto-repeat, menu polling, swap sticks, stick drift, turn gating, end to end), `tests/integration/test_input_*.py` (per screen). How to run: `.claude/TESTING_GUIDE.md`.

## Debug checklist

1. Does the event reach `InputHandler` and which context does `_get_current_context()` return?
2. Is `_execute_action()` reached, or is the event intercepted earlier (help, lore viewer, popups)?
3. Is `renderer` set?
4. For stick issues, which polling branch runs? Is the new modal flag in both branch conditions?
5. Check method names with `hasattr` - help menu classes differ.
