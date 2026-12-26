# Rogue Signal Protocol - Developer Guide

**Version 1.1.0** - A coffee break cyberspace stealth roguelike built with Python and TCOD

> **For players**: See [README.txt](../README.txt) for game instructions.
>
> **For game knowledge**: See the [Wiki](https://github.com/Dragynrain/RogueSignalProtocol/wiki) for game systems, enemies, exploits and controls.
>
> **For developers and modders**: This guide covers running from source, testing, the code layout and modding. It is the main developer document; other developer docs are listed at the end.

Copyright (C) 2025 Adam Forster. MIT License - see [LICENSE](../LICENSE).

![Python](https://img.shields.io/badge/python-3.12-blue.svg)
![Version](https://img.shields.io/badge/version-1.1.0-brightgreen.svg)
![License](https://img.shields.io/badge/license-MIT-blue.svg)

## Overview

Rogue Signal Protocol is a deterministic stealth roguelike: 3 procedurally generated network levels, 8 enemy types, 13 exploits, permadeath, and an Ascension mode for repeat runs. It renders in two modes (graphical sprites or Unicode glyphs) and supports keyboard, mouse and gamepad, on Windows and Linux (including Steam Deck).

Game data does not live in this guide. Use the generated and maintained wiki pages:

- Enemies: [docs/wiki/Enemy-Database.md](wiki/Enemy-Database.md)
- Exploits: [docs/wiki/Exploit-Database.md](wiki/Exploit-Database.md)
- Controls: [docs/wiki/Keybindings.md](wiki/Keybindings.md)

---

## Quick Start

### Prerequisites

- **Python 3.12** (the version CI uses; the pinned numpy needs 3.11 or newer)
- Windows 10/11 is the primary platform; Linux also works

### Setup

```bash
git clone https://github.com/Dragynrain/RogueSignalProtocol.git
cd RogueSignalProtocol
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux
pip install -r requirements.txt
```

### Run

```bash
.venv\Scripts\python.exe RogueSignalProtocol.py
```

To get DEBUG logging, create an empty `debug_mode.flag` file in the folder you run the game from. Without it, only warnings and errors are logged.

### Where files go

The game picks a data directory at startup (`src/rsp/core/file_paths.py`):

1. Portable mode: the current working directory, if it is writable.
2. Otherwise: `%LOCALAPPDATA%\RogueSignalProtocol` on Windows, `~/.local/share/RogueSignalProtocol` on Linux.

Inside it:

- `logs/game_debug.log` (with `debug_mode.flag`) or `logs/game_errors.log` (without)
- `saves/user_settings.json` and save files

---

## Tech Stack

- **Engine**: python-tcod (version pinned in `requirements.txt`)
- **Audio**: miniaudio
- **Build**: PyInstaller
- **Tests**: pytest with pytest-xdist and pytest-cov, about 4,700 test functions
- **Data**: JSON files for content, rules, narrative, sprites and default bindings

---

## Project Structure

```
RogueSignalProtocol/
├── RogueSignalProtocol.py       # Entry point (sets up logging, calls rsp.core.loop.main)
├── src/rsp/                     # Game package
│   ├── core/                    # Loop, engine, session, config, data loading, file paths
│   ├── entities/                # Player, Enemy, positions, EnemyManager
│   ├── combat/                  # Exploits, inventory, turn processing
│   ├── level/                   # Map, generation, pathfinding, visibility
│   ├── input/                   # Keyboard, mouse, gamepad, bindings
│   ├── rendering/               # Graphics and glyph rendering, coordinate helpers
│   ├── ui/                      # Menus, help, dialogues, HUD
│   ├── systems/                 # Audio, achievements, ascension, save, persistence
│   └── utils/                   # Colors, unicode, narrative helpers
│
├── game_content.json            # Enemies, exploits, upgrades, networks, difficulty
├── game_rules.json              # Version, balance, colors, UI, audio settings
├── narrative_content.json       # Story fragments and narrative text
├── graphics_tiles.json          # Sprite mappings
├── default_bindings.json        # Default keyboard and gamepad bindings
│
├── graphics/                    # PNG sprites (pixel-art set under graphics/rsp/)
├── sound/                       # 39 WAV sound effects
├── music/                       # OGG tracks plus victory.wav
├── KreativeSquare.ttf           # Game font
│
├── build/                       # Build and release scripts (see build/BUILD_GUIDE.md)
├── packaging/linux/             # AppImage and AUR packaging
├── docs/                        # Developer docs, wiki source, art docs
│
├── tests/
│   ├── unit/                    # Isolated tests
│   ├── integration/             # Multi-system tests
│   ├── smoke/                   # Fast checks of critical paths
│   ├── regression/              # Tests for fixed bugs
│   ├── agents/                  # Scripted play-through agents
│   └── fixtures/                # Shared fixtures and test data
└── pytest.ini                   # Test configuration
```

---

## Testing

`pytest.ini` sets the defaults: parallel runs (`-n auto`), coverage with a 70% gate, and `--maxfail=3`.

```bash
# Full suite
.venv\Scripts\python.exe -m pytest

# One module (add --no-cov, or the 70% coverage gate fails a partial run)
.venv\Scripts\python.exe -m pytest tests/unit/test_<module>.py -v --no-cov

# Re-run only the last failures
.venv\Scripts\python.exe -m pytest --lf --tb=short --no-cov

# Include tests that play real audio (skipped by default)
.venv\Scripts\python.exe -m pytest --audio
```

CI (`.github/workflows/ci.yml`) runs the suite on Windows and Linux with Python 3.12 on every push and pull request to `main`.

There is no tracked pre-commit hook, so a fresh clone does not run tests on commit. Run the suite yourself before you push.

### Test conventions

- Write the failing test first, then the fix.
- Prefer real game objects over mocks.
- Reuse fixtures from `tests/fixtures/` (`quick_fixtures.py`, `simple_fixtures.py`, `real_game_data.py`, `standard_patterns.py`). Example of a behavior test: `tests/unit/test_enemy_ai_behavior.py`.
- See [TEST_QUALITY_TOOLS.md](TEST_QUALITY_TOOLS.md) for the isolation checker.

---

## Building

```bash
build\build.bat            # release build (the default)
build\build.bat alpha      # alpha or beta: adds debug_mode.flag for DEBUG logging
./build/build-linux.sh     # Linux
```

`build.bat` needs 7-Zip at `C:\Program Files\7-Zip\7z.exe`. It writes `dist\` and a zip plus `.sha256` in `releases\`.

Build types, outputs, itch.io and GitHub release steps are in [build/BUILD_GUIDE.md](../build/BUILD_GUIDE.md). Linux packages are covered in [packaging/linux/README.md](../packaging/linux/README.md).

---

## Code Architecture

### Where things live

**Core (`rsp.core`)**
- `loop.py` - Main loop, menus and rendering coordination
- `engine.py` - Game engine: player, enemies, turns and game state
- `session.py` - Session and level progression
- `config.py` - `GameConfig` (rules, loaded with `GameConfig.load_from_json()`) and `GameSettings` (user settings)
- `data_loading.py` - `DataLoader.load_config()` and JSON loading
- `file_paths.py` - Portable or system data directory

**Entities (`rsp.entities`)**
- `characters.py` - `Enemy` class: state, vision, movement queue (`move_queue`)
- `enemies.py` - `EnemyManager` (enemy collection)
- `player.py`, `position.py`, `base.py`

**Combat (`rsp.combat`)**
- `combat.py` - Exploit system (`_execute_specific_exploit()`)
- `turn_manager.py` - Turn processing, enemy updates, awareness and alerts
- `inventory.py`

**Level (`rsp.level`)**
- `generator.py` - Level generation
- `map.py`, `pathfinding.py`, `visibility.py`, `placement.py`

**Input (`rsp.input`)**
- `handler.py`, `gameplay.py`, `modals.py` - Input handling
- `mappings.py` - Bindings, loaded from `default_bindings.json`
- `actions.py` - `InputAction` enum
- `gamepad.py`

**Rendering (`rsp.rendering`)**
- `core.py`, `graphics.py`, `glyphs.py`, `ui.py`
- `coordinates.py` - `CoordinateHelpers` for TCOD array access

**UI (`rsp.ui`)**
- `help_content.py` - All in-game help text
- `menu_controls.py` - Key and button remapping screen
- `menus.py`, `dialogue.py`, `message_log.py`, `status_bar.py`

**Systems (`rsp.systems`)**
- `audio.py` - `SoundManager` (miniaudio)
- `achievements.py`, `ascension.py`, `save.py`, `persistence.py`

### Patterns to follow

**No hardcoded fallbacks.** Game data comes from JSON. A missing required file stops the game at startup.

**Two separate logs.** `logging.debug(...)` writes to the console and log file and must be ASCII only. `MessageLog.add_message(...)` writes to the in-game log and can use Unicode.

**TCOD coordinates.** Functions take `(x, y)` but console arrays are indexed `[y, x]`. Use `CoordinateHelpers` instead of indexing `console.rgba` directly:

```python
from rsp.rendering.coordinates import CoordinateHelpers
CoordinateHelpers.set_alpha_region(console, x=10, y=5, width=30, height=15, alpha=255)
```

There are three coordinate spaces that must not be mixed: console cells (80x50), the game viewport (55x44 in glyph mode, about 27x21 in graphics mode), and SDL pixels for sprites.

---

## Modding and Configuration

### Configuration files

Required (the game exits if any is missing):

- `game_content.json` - top-level keys `enemy_types`, `exploits`, `upgrades`, `network_configs`, `difficulty_multipliers`, `metadata`
- `game_rules.json` - `version`, `gameplay`, `balance`, `colors`, `ui`, `audio`, `ascension` and more
- `narrative_content.json` - story fragments
- `graphics_tiles.json` - sprite mappings
- `default_bindings.json` - default controls

Optional:

- `<data dir>/saves/user_settings.json` - user preferences, created with defaults if missing

### Examples

An exploit in `game_content.json`:

```json
"system_hop": {
  "name": "System Hop",
  "ram": 3,
  "heat": 30,
  "range": 6,
  "category": "stealth",
  "damage": 0,
  "targeting": "SINGLE",
  "effect_radius": 0,
  "effect_duration": 0,
  "description": "Instantly teleport to any visible blind spot within 6 tiles...",
  "help_summary": "Teleport range 6"
}
```

An enemy in `game_content.json`:

```json
"scanner": {
  "symbol": "S",
  "cpu": 35,
  "vision": 5,
  "movement": "STATIC",
  "name": "Scanner",
  "damage": 0,
  "description": "Stationary surveillance node..."
}
```

A sprite in `graphics_tiles.json`:

```json
"Scanner": {
  "file": "rsp/scanner.png",
  "tintable": false,
  "file_compact": "rsp/48/scanner.png"
}
```

`file` is relative to `graphics/` and is the 64 px sprite; `file_compact` is the 48 px version used in compact mode. The art pipeline is described in [docs/art/STYLE.md](art/STYLE.md).

After changing enemies or exploits, regenerate the wiki data pages with `python docs/generate_wiki.py` (`build.bat` also runs it).

### JSON only (no code)

- Exploit and enemy stats: damage, heat, RAM, range, CPU, vision
- Balance values in `game_rules.json` (for example `gameplay.default_player_cpu`, `gameplay.max_heat`)
- Colors in `game_rules.json` under `colors`
- Story fragments in `narrative_content.json`
- Sprites: add a PNG under `graphics/` and point `graphics_tiles.json` at it

### Needs code

**New exploit**
1. Add the entry to `game_content.json`.
2. Add a case in `_execute_specific_exploit()` in `src/rsp/combat/combat.py` and implement it.
3. Optionally add a sound (below).
4. Check the help screen in `src/rsp/ui/help_content.py` (exploit summaries come from `help_summary`).
5. Write tests.

**New enemy type or behavior**
1. Add the entry to `game_content.json`. Enemy symbols must be capital letters A-Z (a test enforces this).
2. Add a sprite and a `graphics_tiles.json` entry.
3. Add behavior in `src/rsp/entities/characters.py` (`Enemy`) or `src/rsp/combat/turn_manager.py` if it is special.
4. Update help and write tests.

**New control**: follow [NEW_CONTROL_CHECKLIST.md](NEW_CONTROL_CHECKLIST.md).

**New sound effect**
1. Add a WAV file to `sound/`.
2. Register its key in `SoundManager.preload_sounds()` in `src/rsp/systems/audio.py`.
3. Play it with `sound_manager.play_sound("key")`.

### Assets

- **Sprites**: PNG with transparency, under `graphics/rsp/` (64 px) and `graphics/rsp/48/` (48 px). See [docs/art/STYLE.md](art/STYLE.md).
- **Sound effects**: WAV in `sound/`.
- **Music**: OGG in `music/` (`main_menu.ogg`, `level1_stealth.ogg`, `level2_infiltration.ogg`, `level3_core.ogg`), plus `victory.wav`.
- **Font**: `KreativeSquare.ttf` (TrueType).

---

## Code Guidelines

- Prefer simple functional code. One purpose per module.
- Keep files under about 20,000 tokens; split them before they grow past that.
- Bounds-check before array access.
- Type hints on public functions; use `X | None` rather than `Optional[X]`.
- Comments explain why, not what.
- No emoji or em dashes in comments, docs or public text.
- Commit messages: clear and technical, no AI attribution lines.

Tool setup for black, ruff and mypy is in [CODE_QUALITY_TOOLS.md](CODE_QUALITY_TOOLS.md).

How to fork, branch and open a pull request is in [CONTRIBUTING.md](../CONTRIBUTING.md).

### Reporting bugs

Open a GitHub issue with steps to reproduce, expected and actual behavior, your OS, and the log file from `<data dir>/logs/` (`game_debug.log` if you ran with `debug_mode.flag`).

---

## Other developer docs

- [CONTRIBUTING.md](../CONTRIBUTING.md) - Contribution workflow and content guidelines
- [build/BUILD_GUIDE.md](../build/BUILD_GUIDE.md) - Building and publishing
- [packaging/linux/README.md](../packaging/linux/README.md) - Linux packaging (AppImage, AUR)
- [docs/RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) - Release steps
- [docs/CODE_QUALITY_TOOLS.md](CODE_QUALITY_TOOLS.md) - black, ruff, mypy, pydeps
- [docs/TEST_QUALITY_TOOLS.md](TEST_QUALITY_TOOLS.md) - Test isolation and hook-bypass scripts
- [docs/NEW_CONTROL_CHECKLIST.md](NEW_CONTROL_CHECKLIST.md) - Every place to update when adding a control
- [docs/art/STYLE.md](art/STYLE.md) - Sprite art style and pipeline

Instructions for AI coding agents live in `CLAUDE.md`, `AGENTS.md` and `.claude/`.

### External links

- [python-tcod documentation](https://python-tcod.readthedocs.io/)
- [Project repository](https://github.com/Dragynrain/RogueSignalProtocol)

---

**Rogue Signal Protocol** - Copyright (C) 2025 Adam Forster - MIT License
