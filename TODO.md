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
- Crowd Control cannot unlock: nothing in `src` writes `session.aoe_multi_kills`.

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

## GUI review: design questions (2026-12-25)

Checked in a playtest with scripts/playtest_captures.py: frames rendered through the game's own
pipeline in a hidden window at 1920x1080, normal and compact, plus grayscale copies and
measurements (metrics.json). Rerun it after GUI changes. Fixed in the same pass: Admin cone (now no cone plus an info panel line),
arrows over pickups, aiming cursor states, zones over known walls, code dot key, condition
names, warning colours by share of max, Map Tile Size label, halo build time and preloading.
What is left, with what the playtest showed:

Needs a decision:
- Floor brightness. Measured luma (0-255) at 1080p: visible floor about 11, remembered floor
  about 7, unexplored about 2, in all three networks. They read apart on a good monitor, but a
  display that crushes blacks, or limited-range output (0-16 shown as black), shows all three
  as black. Fixing it means lifting the floor art or adding a brightness setting.
- No control for glow strength or text size. Reduced Motion stills halos but keeps them bright.
  The grouped Settings menu has room for about two more options under Display.
- Exploit pickups all share one capsule; only category tint differs. A per-exploit mark needs
  new art.
- Walls (riveted panels) and programs (light shapes) still differ in style. Art call.

Looked at, no change made:
- Player ring (1.36 tiles wide): overlaps the outline of a sprite on the next tile at 64 and
  48 px, but the gem stays centred on its own tile, so the tile is never in doubt.
- State badges (0.42 of the tile): sit in the top right corner; on the Admin they cover the
  right tip of the crown. Readable at 48 px.
- Player vs CPU upgrade: different shapes (centred diamond in a ring vs tall hexagonal gem),
  still distinct in grayscale.
- Red pickups vs enemies: with the pale pickup halo and their platform shapes, CPU nodes did not
  read as enemies in a 7-enemy room once the Admin's red flood was gone.
- Neighbouring halos: no visible wash-over in the crowded test room.
- Floor hatches and vents: very faint, small squares; nothing in the captures looked like a
  pickup. Worth one question to new players.
- Crossing paths in the same state: dots keep each path joined to its enemy; two met at one tile
  in the test without hiding either arrow.
- Particles over the UI: an explosion at the map edge covers the exploit bar and log for under a
  second. The game is turn-based, so nothing must be read in that time. Kept as a feature.
- Halo colour shows one condition at a time (critical, then invisible, infected, slowed). The
  conditions row now lists harmful ones first under their halo names, which covers the rest.
- Warm frames: about 18-24 ms at 1080p, 40% of it console text drawing (render_char_safe and
  its colour checks). Fine for a turn-based game; the place to look if frame time matters.
- Clearing the texture cache (what a tile-size change does) sometimes costs a frame of 0.8 to
  1 s in the playtest script, about one run in three; other runs take 70 ms. Probably the GPU
  driver freeing a hundred textures at once. Rare in play (only on a resize across a tile-size
  step), but worth a look if players report a stall when resizing.
