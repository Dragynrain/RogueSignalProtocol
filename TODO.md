# TODO - Verified Codebase Issues

Last scanned: 2026-12-20 (docs audit). Each item was checked against the code on that date.

---

## Packaging and build

- `packaging/linux/PKGBUILD` depends on `sdl2_mixer`, and CI (`ci.yml`, `release.yml`) installs
  `libsdl2-mixer-dev`. Audio is miniaudio now, so the mixer dependency looks unneeded. Check
  whether `sdl2`/`sdl2_ttf` are still needed too.
- `build/clean.bat` deletes `RogueSignalProtocol.spec`, a tracked file CI needs, and uses a bare
  `cd ..`, so it only works when run from inside `build\`.
- AppStream IDs disagree: `release.yml` and `build-appimage.sh` write
  `com.dragynrain.roguesignalprotocol.appdata.xml`, the shipped files use
  `info.aforster.roguesignalprotocol`. The `info.aforster` `.desktop` has
  `Exec=rogue-signal-protocol`, which exists only in the AUR install.
- `packaging/linux/build-appimage.sh` defaults the version to `0.9.0-beta`.
- `build/bump-version.py` defaults the type to `beta`, and the metainfo entry it adds has
  `type="development"` and placeholder text.
- `build/push-itch-linux.sh` suggests `--pattern 'RogueSignalProtocol-*-Linux*'`, which does
  not download the AppImage it then requires.

## Dev tooling

- `black`, `ruff`, `mypy` and `pydeps` are not in `requirements.txt` (no dev requirements file),
  but the local pre-commit hook calls them.
- The pre-commit hook is not tracked in git, so a fresh clone runs no checks before commit.
- `scripts/check_test_isolation.py` runs plain pytest, so `pytest.ini` addopts
  (`--maxfail=3`, `-n auto`, `--cov-fail-under=70`) make every single-test rerun "fail". It should
  pass `-o addopts=""`. It also prints emoji.

## Dead code

- `GameConfig.get_enemy_difficulty_multiplier` (`src/rsp/core/config.py`) has no callers, so the
  `difficulty_multipliers` block in `game_content.json` does nothing.
- `ADJACENT_DISTANCE_THRESHOLD` (`config.py`, `game_rules.json`) is loaded but never used.
- `trace_reduction_on_level: 50` in `game_rules.json` is unused; trace always resets to 0 on a new
  level (`src/rsp/level/coordinator.py`). Decide which is intended.

## Game bugs

Confirmed:
- Achievements screen never lists the 10 `early` (Getting Started) achievements:
  `src/rsp/ui/menu_achievements.py` category list has no `"early"` entry.
- Crowd Control cannot unlock: nothing in `src` writes `session.aoe_multi_kills`.
- Look mode on the player never shows Traffic Masquerade: `src/rsp/utils/inspection.py` checks
  `invisible_turns`, the real key is `traffic_masquerade_turns`.
- Achievement popups (`show_achievement_popups`) can only be turned off by editing
  `user_settings.json`. There is no Settings menu entry.

Reported by the docs audit, not re-checked:
- Cooling node description says "Single-use per visit" (`game_rules.json` terrain_descriptions),
  but nodes apply every turn you stand on them below A13.
- Master Hacker needs 12 different exploits, but a run offers about 9 random exploit pickups.
- Explorer needs a new story fragment, which only spawns on Level 3 about half the time.
- Enemy Database text says "encounter all enemy types"; the rule is kills of 5 types.
- A16 only overrides room size; its `cover_cluster_chance`, `wide_corridor_weight` and
  `alcove_chance` are ignored (`src/rsp/level/generator.py` ~228).
- Message pattern types `alert`, `system`, `combat`, `stealth` have no matching colour keys.
- Speed Boost text says "2 moves per turn"; the code gives 3 actions per enemy turn.
- `build/push-itch.bat` reads `%ERRORLEVEL%` inside an else block without delayed expansion.
- `src/rsp/utils/mouse.py` `convert_to_tile_coords` uses the tcod-deprecated `event.pixel` /
  `event.tile`.
- The local pre-commit hook's failure message suggests `--no-verify`, against the repo rule.
