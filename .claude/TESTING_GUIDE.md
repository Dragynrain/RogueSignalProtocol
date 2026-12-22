# Testing Guide

## Running tests

`pytest.ini` addopts always apply: `--strict-markers --strict-config --verbose --tb=short --cov=. --cov-report=... --cov-fail-under=70 --durations=10 --maxfail=3 -n auto`. Consequences:

- A single-file run fails the 70% coverage gate and spins up xdist workers. Override addopts for small runs.
- `--maxfail=3` stops early; pass `--maxfail=N` to see more.
- `log_cli = true` at INFO, so add `-q` to keep output short.

```bash
# One file / one area (no coverage, no xdist)
.venv/Scripts/python.exe -m pytest tests/unit/test_grid_distance.py -q -o addopts=""
.venv/Scripts/python.exe -m pytest tests/ -k "gamepad" -q --tb=short -o addopts=""

# Iterate on failures
.venv/Scripts/python.exe -m pytest --lf -q --tb=short -o addopts=""

# Full suite, same as the pre-commit hook
.venv/Scripts/python.exe -m pytest tests/ -q --tb=short -n auto -o addopts=""

# Full suite with the coverage gate (uses addopts as written)
.venv/Scripts/python.exe -m pytest tests/
```

`--no-cov` also works (keeps the other addopts, including `-n auto` and `--maxfail=3`).

Keep output small: run the smallest relevant subset, use `--lf` while fixing, use `-q`, and run the full suite once at the end.

## Pre-commit hook

`.git/hooks/pre-commit` is local only (not tracked in git). It runs:

1. `black . --check` - warning only unless `BLOCK_ON_BLACK=1`
2. `ruff check .` - warning only unless `BLOCK_ON_RUFF=1`
3. `mypy .` - warning only unless `BLOCK_ON_MYPY=1`
4. `.venv/Scripts/python.exe -m pytest tests/ -q --tb=short -n auto -o addopts=""` - blocking

The hook's failure message mentions `--no-verify`. Do not use it: fix the failing tests.

## CI

`.github/workflows/ci.yml` runs on push and PR to `main`, Python 3.12:

- `test-windows`: `python -m pytest tests/ --no-cov --timeout=60 -x --tb=short` with `SDL_VIDEODRIVER=dummy`, `SDL_AUDIODRIVER=dummy`
- `test-linux`: same command under `xvfb-run -a`
- `build-linux`: PyInstaller build with `RogueSignalProtocol-linux.spec`, after `test-linux`

`-x` stops on the first failure, and the 60 s per-test timeout is tighter than the local 300 s (`timeout` in pytest.ini).

## Layout

| Dir | Contents |
|-----|----------|
| `tests/unit/` | Single module or function, fast, mocks allowed |
| `tests/integration/` | Several systems together, real config and engine |
| `tests/agents/` | Scripted playthrough agents built on `GameTestAgent` |
| `tests/regression/` | Tests pinned to specific fixed bugs |
| `tests/smoke/` | Broad "does it run" checks (menus, exploits, victory run, first 5 minutes) |
| `tests/compatibility/` | Currently empty |
| `tests/fixtures/` | Shared helpers (below) |

Top level: `tests/conftest.py` (global fixtures and options), `tests/test_agent.py` (`GameTestAgent`), `tests/test_no_unicode_in_logging.py` (ASCII-only logging check).

Autouse fixtures in `tests/conftest.py` run for every test: a per-worker data dir with `saves/user_settings.json` removed before each test, `GameEngine()` gets a `NullSoundManager` unless the test is marked `audio` or lives in an audio module (a real `SoundManager` decodes every sound, about 0.8 s), the input device tracker is reset to keyboard, and random seeds are fixed per test.

Fixtures in `tests/fixtures/`:

- `quick_fixtures.py` - `quick_engine()`, `positioned_enemy()`, `hostile_enemy()`, `silent_settings()`, `mock_sound_manager()`
- `simple_fixtures.py` - `player()`, `enemy()`, `create_test_map()`, `enemy_builder()`, `map_builder()`, scenario helpers, `minimal_mock_game()`
- `real_game_data.py` - `create_real_enemy()`, `create_test_map_with_real_tiles()` (real GameData, no mocks)
- `standard_patterns.py` - `create_basic_game_environment()`, `create_combat_scenario()`, `create_stealth_scenario()`, `create_multi_enemy_scenario()`

Prefer real game data over mocks.

## Markers and options

Markers (`--strict-markers` is on, so unregistered markers fail): `unit`, `integration`, `slow`, `network`, `gui`, `regression`, `smoke`, `performance`, `property`, `flaky`, `skip_file_isolation`, `audio` (pytest.ini), plus `linux_only`, `windows_only`, `cross_platform` (registered in `tests/conftest.py`).

Options from `tests/conftest.py`:

- `--audio` - run tests marked `audio` (skipped by default)
- `--full` - same as `--audio`

`windows_only` / `linux_only` tests are skipped automatically on other platforms.

## Where to look for tests

| Changed code | Tests |
|--------------|-------|
| `src/rsp/entities/base.py` (Position, distance) | `tests/unit/test_grid_distance.py`, `test_position_equality.py` |
| `src/rsp/entities/characters.py` | `tests/unit/test_game_characters.py`, `test_enemies.py`, `test_enemy_ai_behavior.py`, `test_enemy_movement.py` |
| `src/rsp/combat/combat.py` | `tests/unit/test_game_combat.py`, `test_combat_exploits.py` |
| `src/rsp/core/config.py` | `tests/unit/test_game_config.py`, `test_config_fail_fast.py`, `test_configuration_settings.py` |
| `src/rsp/core/loop.py` | `tests/integration/test_game_loop_integration.py`, `test_input_edge_cases.py`, `test_menu_auto_repeat_real.py` |
| `src/rsp/input/gamepad.py`, `analog.py` | `tests/unit/test_gamepad_handler.py`, `test_gamepad_integration.py`, `tests/integration/test_gamepad_*.py` |
| `src/rsp/input/mappings.py` | `tests/unit/test_input_mapper_bindings.py`, `test_input_mappings_json.py` |
| `src/rsp/input/coordinates.py`, `src/rsp/utils/mouse.py` | `tests/unit/test_input_mouse_handling.py`, `test_menu_mouse_handler.py`, `tests/integration/test_mouse_interaction_contexts.py` |
| `src/rsp/rendering/coordinates.py` | `tests/unit/test_coordinate_helpers.py`, `test_rendering_coordinates.py` |
| `src/rsp/rendering/glyphs.py`, `graphics.py`, `core.py` | `tests/unit/test_glyph_rendering.py`, `test_movement_arrows.py`, `tests/integration/test_rendering_integration.py` (they make render errors fail the test) |
| `src/rsp/rendering/font_loader.py` | `tests/unit/test_font_loader.py` |
| `src/rsp/rendering/dimensions.py` | `tests/unit/test_tile_dimension_calculator.py`, `test_viewport_rendering.py` |
| `src/rsp/level/visibility.py` | `tests/unit/test_visibility_manager.py`, `test_vision_line_of_sight.py` |
| `src/rsp/level/map.py`, `generator.py` | `tests/unit/test_map.py`, `test_map_generation.py`, `tests/integration/test_generated_maps.py` (shared set of generated maps, one test per invariant) |
| `src/rsp/systems/save.py` | `tests/unit/test_game_state_persistence.py`, `tests/integration/test_save_load.py` |
| `src/rsp/systems/audio.py` | `tests/unit/test_audio_system.py` |
| `src/rsp/systems/achievements.py` | `tests/unit/test_achievements.py`, `tests/integration/test_achievement_*.py` |
| Any logging call | `tests/test_no_unicode_in_logging.py` |

For anything else, `-k "<keyword>"` over `tests/` usually finds the right files.

## Choosing a test type

- One function or calculation: unit test in `tests/unit/`.
- Two or three systems interacting (config + engine, input + menu): integration test.
- Full gameplay (reach a gateway, survive N turns, fuzzing): agent test. Use sparingly; assert loosely (no crash, invariants hold).

Agent tests live mostly in `tests/agents/`, with older ones in `tests/integration/` (`test_chaos_agent.py`, `test_drunk_agent.py`, `test_exploration_agent.py`, `test_gamepad_chaos_agent.py`, `test_scenario_agent.py`). See `.claude/AGENT_DEVELOPMENT.md`.

## TDD

1. Write a failing test that reproduces the bug or specifies the feature.
2. Run it and confirm it fails for the expected reason.
3. Implement the minimum fix.
4. Re-run the test, then the related area (`-k`), then the full suite.

Model new unit tests on an existing one, for example `tests/unit/test_grid_distance.py`:

```python
from rsp.entities.base import Position

def test_diagonal_distance():
    center = Position(5, 5)
    assert center.grid_distance_to(Position(6, 6)) == 1
```
