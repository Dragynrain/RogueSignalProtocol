# Graphics redo plan

**History record, not the current spec.** The living spec for graphics-mode art is
[art/STYLE.md](art/STYLE.md). Sections 1 to 5 describe the robot "shared chassis"
direction, which the abstract cyberspace switch (section 7, 13 December 2026)
replaced. Later readability work (state badges, Reduced Motion, High-Vis Cones,
player ring, hit numbers, 2x tiles at 4K) is in STYLE.md and CHANGELOG.md only.

A plan to remake the graphics-mode sprites with the pipeline built for ACSVM
(`D:\Projects\ACSVM\docs\art\pirates-style.md`, `fantasy-style.md`) and Salt and
Cedar (`D:\Projects\SaltAndCedar\art\PIPELINE.md`): SwarmUI, Z-Image Turbo,
Qwen-Image-Edit 2511, a kit LoRA trained on finished tiles, and scripted
cut/snap/tidy/check steps.

## 1. What is wrong with the current set

Contact sheet of the 26 sprites in `graphics_tiles.json`, at 128 px and at the
real 64 px, checked December 2026.

- **No shared pixel scale.** Sources are 512x512 with 35,000 to 72,000
  colours, no palette and no pixel grid. The bot is drawn in blocks about
  16 px wide, the virus and player in 2 to 4 px detail. `tiles.py` shrinks
  them with Lanczos to 64 or 48, so fine ones blur and coarse ones ring.
- **Three rendering styles.** Flat neon pixel art (most enemies), a
  photo-like grid (floor, wall, blind spot) and glossy 3D icons (codehack is a
  rendered book, exploit an app button).
- **Mixed framing.** Some pickups sit in a drawn frame (cooling node, CPU node,
  RAM, ghost node, firewall), others float. Patrol and Hunter are top-down
  ships, Bot is a face, Scanner an eye, Virus a sun: no family.
- **The wall is warm tan brick** in a cool neon world, and reads as floor tiles.
- **The player is the weakest sprite**: thin, white, the smallest silhouette on
  the screen.
- **Colours ignore the game's own code.** Glyph mode and the help screens colour
  enemies by behaviour (`help_content.py`: static yellow, mobile orange,
  aggressive red) and exploits by category (combat crimson, stealth purple,
  utility cyan, emergency orange). The sprites follow none of it.

The 20 wall, 12 floor and other numbered variants are alternatives of one
picture, not variation the game uses: one file per entity is loaded.

## 2. Direction

**"Dark grid, neon programs"** (round 0 confirmed it reads at 64 px). Near-black navy ground with a faint
grid, walls as raised lit blocks, every program a glowing geometric entity
drawn with one construction language:

- **Security programs share a chassis**: one core shape (for example a hex
  kernel with a lens) and a role-specific shell. Scanner is the core with an
  antenna array, Patrol adds legs or treads, Firewall is a wide slab, Hunter is
  sharp and forward-leaning, Admin is the core crowned and armoured. Family
  first, silhouette second.
- **Behaviour colour is baked in** as the accent ramp: yellow for static,
  orange for mobile, red for aggressive, so a sprite and its glyph agree.
- **The player is cyan and light**: a light grey or white suit with cyan
  lines, the brightest figure on the map, with the largest silhouette of any
  non-boss. Round 0's navy suit vanished into the navy floor.
- **Every figure gets a 1 px lit rim** on its top-left in its behaviour colour,
  added in post-processing, so dark steel bodies stand off the dark floor.
- **Pickups are objects, not framed icons**: a coolant canister, a CPU die, a
  RAM stick, a ghost-node beacon, each in its resource colour.
- **Bright base, moods for darkness** (ACSVM's rule): art is drawn bright and
  per-network looks come from palette ramps, not a second art set.

Alternative to test alongside: chunkier 32-in-64 pixel art (each art pixel 2x2
screen pixels), which survives the 48 px compact size better.

## 3. Technical choices

- **Native 64 px tiles, drawn at 1:1.** Tiles are a fixed 64 (normal) or 48
  (compact) square (`dimensions.py`, `game_rules.json`), so the art can be real
  pixel art at 64. Compact gets its own 48 px set made by k-centroid shrink plus
  tidy and a hand check, not a runtime Lanczos resize.
- **Models** (licences checked for commercial use and training on outputs):
  Z-Image Turbo FP8 mix, 8 steps, CFG 1 for generation; Qwen-Image-Edit 2511
  Q4_K_M with the 4-step Lightning LoRA for edits; Wan 2.2 I2V for any real
  animation. No FLUX.1 dev (non-commercial, forbids training on outputs).
- **Background key: flat green.** ACSVM cut on magenta, but this palette uses
  purple and magenta (stealth, Admin). Round 0 tried black and green: on black
  the model rings dark subjects with a thick white sticker border; on green it
  draws a clean dark navy outline. Keep subjects off pure green.
- **Glow is a layer, not baked in.** A soft halo baked into a tile becomes a
  muddy fringe after the cut. Use ACSVM's emissive layer (`emissive.py`): the
  lit pixels drawn again additively at runtime, so glow can pulse and dim with
  alert state.

## 4. Pipeline (ACSVM's, adapted)

Raw art and scripts live outside this repo (`D:\Projects\RSP-art`, like
`ACSVM-research`). ACSVM's scripts are GPL-3.0 and this repo is MIT: keep the
pipeline in the art folder, or relicense the copied scripts before any land
here (your call, you own both).

1. **Style sheet** `docs/art/STYLE.md`: direction, palette ramps, framing per
   group, prompt template, construction language for the chassis.
2. **Palette** `docs/art/palette.json`: about 40 to 60 colours in hue-shifted
   ramps built around the gameplay colours above, grown with `palgaps.py` as
   ACSVM did.
3. **Round 0 is done** (`RSP-art/round0/README.md`): plain Z-Image with the
   full style prompt, no ACSVM LoRA. The pirate and fantasy LoRAs gave no gain
   on figures and more sticker borders; they cut texture noise by a third,
   which the wall redesign below makes moot.
4. **Model sheet first.** Scanner and hunter already read as one family from
   text alone ("hexagonal dark steel core with one round lens"). Pick the
   Scanner, then derive the other six enemies from it with Qwen-Image-Edit
   ("same style, proportions and core; now a patrol unit on four legs") where
   text alone drifts. Same for the player. ACSVM's rule: edit from the nearest
   picture, change one property at a time.
5. **Generate** with `RSP-art/scripts/gen.py` (JSON subject list, seeds 701 to
   703, per-group framing line), pick by eye at 64 px.
6. **Cut, snap, tidy**: `sprite64.py` (crop, k-centroid to 60 px, baseline),
   `palsnap.py`, `tidy.py` (specks, strays, 1 px outline).
7. **Hand finish** with edits stored as data (`faces.py` style JSON), so a
   re-run reproduces them. Lenses and eyes are this game's faces: at 64 px they
   need placed pixels.
8. **Terrain**: floor and blind spot as textures, `quilt.py` for seams,
   `terrain64.py` to shrink. Round 0 floors are calm and dark at 1x; check
   repeats on a full room (one pirates floor left a dot grid). Walls are not
   textures: shrunk wall textures came out as busy brickwork with 1,000 to
   2,000 stray pixels and no read as a raised block. Make them as designed
   pieces (large blocks, a lit top edge, a dark face) for autotiling.
9. **Kit LoRA** `rspsignal style.` (OneTrainer, Z-Image DeTurbo 16GB preset,
   rank 16, no flip, no crop jitter): v1 on about 40 flattened raw picks; v2 on
   the finished 64 px tiles scaled 16x nearest onto the key colour, captions
   describing the finished tile. Test each on 6 held-out subjects with
   `loracheck.py` (stray count). Stop when a version stops improving, as
   fantasy v2 did.
10. **Checks**: `kitcheck.py` at 64 and 48, greyscale, three colour-blind
    views, silhouette IoU between enemies. In a stealth game every enemy must
    be told apart at a glance; flag any pair above about 0.8.
11. **Provenance**: one record per tile (model, LoRA, seed, prompt, edits),
    as ACSVM's `provenance.json`. Storefront AI disclosures need it.

## 5. Asset list

| Group | Now | Redo |
| --- | --- | --- |
| Player | 1 | 1, plus 2 to 4 idle frames |
| Enemies | 8 | 8 from one chassis, idle frames for each |
| Terrain | 3 | Floor with 4 variants, wall as autotile (16 joins), blind spot |
| Pickups | 8 | Cooling node and upgrade, CPU node and upgrade, RAM, ghost node, codehack, exploit |
| Special | 5 | Gateway, story fragment, arrow, targeting |
| Network moods | 0 | 4 ramps for the networks in `game_content.json` (First Infiltration, Corporate, Government, Military) |
| Emissive | 0 | One per lit tile |

About 30 base tiles, roughly 120 pictures with frames, variants and wall joins.
Menu and ending backgrounds are illustrations, not tiles: leave them for a
later pass with a separate illustration style.

**Later, if wanted:** one icon per exploit (12) and per codehack type in place
of one tinted icon; hero loops for the Admin with Wan 2.2 (ACSVM 19: ask for
big motion, name the colours that must not change, use first-last-frame
loops).

## 6. Game code (TDD, each behind tests)

Done (13 December 2026, `rsp.rendering.terrain_tiles`, tests in
`tests/unit/test_graphics_terrain*.py`):

1. 64 px sources load unchanged; `file_compact` 48 px files in compact mode;
   small sources scale by nearest neighbour, the old 512 px art by Lanczos.
2. `graphics_tiles.json` floor `variants` (file, file_compact, weight) and wall
   `face`, `face_compact`, `edge_color`.
3. Wall joins from the 4 neighbours: face strip where floor is below, lit edge on
   each side that meets floor; one texture per join pattern, cached.
4. Floor variant picked by a hash of the position (stable, no RNG draw).

Done (14 December 2026, `rsp.rendering.sprite_glow`, tests in
`tests/unit/test_sprite_glow.py`):

5. Glow: an additive halo in each sprite's colour around its filled
   silhouette (nothing inside, so hollow shapes stay hollow), white and tinted
   for tintable sprites, drawn only for what is in view. Settings: `glow` in
   `graphics_tiles.json`.
6. Idle motion by rule: each halo breathes (`glow_pulse`, phase from the map
   position); `pulse_hz` 0 turns it off. (Idle frames came in step 13; the
   Reduced Motion setting, added later, stills the halos.)

Done (14 December 2026, visual polish; tests in `tests/unit/test_overlay_rules.py`,
`test_graphics_overlays.py`, `test_blind_spot_edges.py`, `test_unexplored_tiles.py`,
`test_network_moods.py`, `test_idle_frames.py`, `test_info_panel_layout.py`):

7. Network mood: each network tints the terrain and gives the walls' lit edges
   (and the face strip's lit band) its own colour (`moods` in
   `graphics_tiles.json`): cyan, mint, violet, pale steel.
8. Alert state in the halo: an alert, hostile or disabled enemy's halo takes
   the state colour (white glow, tinted), as does the player's for its status;
   the outline boxes round enemies and the player are gone.
9. Vision cones are drawn under the sprites and merged, one fill per tile in the
   most urgent state's colour, so overlapping cones never stack or recolour a
   sprite (`overlay_rules.merge_vision_cones`).
10. A red frame round the map view pulses once trace passes 75
    (`overlays.trace_vignette`); prediction arrows are drawn at 0.6 of a tile
    and fade by step (`overlays.arrows`).
11. Blind spots dither into the floor where they meet it
    (`terrain_tiles.compose_blind_spot`); unexplored map tiles show faint static
    (`unexplored`).
12. The system log starts at row 11 (was 13); the info panel grows over the
    log's oldest lines for long hover text and closes with its own border.
13. Idle frames for the player (core breathes, trail dots alternate) and the
    Admin (glint across the crown, shards bob), 2.5 frames a second, each
    sprite out of step.

## 7. Order

**Direction change (13 December 2026): abstract cyberspace.** The user asked
for less robots and people and more abstract cyberspace. Take A (wireframe
geometry) won over flat glyph sigils (`RSP-art/round6/README.md`); the full
abstract set (`RSP-art/final/abstract1`: 19 sprites, rule-drawn glass walls,
no silhouette pair at IoU 0.8) was installed in commit `397944c`,
and its own LoRA (`rspabstract style.`, `RSP-art/lora/abs1/README.md`) cuts
stray pixels by about a quarter with the full style prompt. The robot set
below stays in history at commit `2c3f2de`. Style sheet: [art/STYLE.md](art/STYLE.md).

**Second pass (13 December 2026):** round 8 (`RSP-art/round8/README.md`)
remade the seven weakest abstract tiles: a bolder player, a hollow wireframe
patrol, the three nodes on one shared platform, a snowflake cooling upgrade
and a RAM bar without its stray spark. Set `RSP-art/final/abstract2`, worst
silhouette pair 0.77 at 64 and 48 px. The abstract LoRA was retrained on it
(`RSP-art/lora/abs2/README.md`): a third fewer stray pixels than v1 on the
held-out test (63 against 96) and no drift from orange to yellow, but it
draws wireframes as solids, so plain Z-Image stays in every round.

**Walls (14 December 2026):** the abstract glass walls were the brightest large
area on screen and pulled the eye off the sprites, and their face strip and
edges were hard to see. The robot set's wall top and face (64 and 48 px, from
commit `2c3f2de`) are back, under the abstract sprites; edge colour unchanged.
Comparison renders: `docs/art/compare/`.

**Larger pickups (14 December 2026):** round 9 (`RSP-art/round9/README.md`)
recut the cooling, CPU and RAM upgrades, the exploit and the fragment from
their raw picks at 40, 50, 54, 54 and 50 px (were 32, 38, 44, 42, 40); the
code hack stays at 42 because tokens of one size overlap at IoU 0.8. Worst
pair 0.79 at 64 px, 0.78 at 48 (`RSP-art/scripts/silhouettes.py`). Set
`RSP-art/final/abstract3`.

**Hand fixes (14 December 2026):** round 10 (`RSP-art/round10/README.md`)
went over every tile at 64 and 48 px twice and fixed eight by hand, as edits
stored in `RSP-art/abstract/edits.json`: the admin's side shards and the
patrol's motion lines were specks and are now small shards and dashes, the CPU
node's chip is a square die with pins in place of a round blob, the CPU
upgrade's face is one flat red with traces, the cooling upgrade lost its stray
lines and specks, the inhibitor's fill is one navy, and at 48 px the scanner's
rings are redrawn by rule and the code hack lost its grey specks. The 48 px
admin, patrol, CPU node chip and CPU upgrade traces are drawn by hand after
the shrink. Worst silhouette pair unchanged (0.79 at 64, 0.78 at 48). Set
`RSP-art/final/abstract4`; room render `docs/art/compare/pass3_before_after.png`.

**Colour-blind check (14 December 2026)**, `RSP-art/check/abs3`: OKLab
distance between the enemy behaviour colours (each sprite's main colour,
Machado 2009 simulations). Orange (mobile) and red (aggressive) are the
closest pair: 0.12 normal, 0.12 protan, 0.07 deutan, 0.08 tritan; yellow to
orange is 0.17 or more and every group to the player 0.18 or more. Under
deutan red reads as dark olive and orange as yellow. Shape and the alert
outline still separate them; separating by colour alone would need a
lightness gap between orange and red, a change to the glyph-mode colours too.

**Visual polish (14 December 2026):** round 11 (`RSP-art/round11/README.md`).
Art: the vent and hatch floor details pulled down to the floor grid's dim
navy; the bot's body half a step lighter (orange2) and the hunter, virus and
inhibitor's coral highlight one step deeper (red1), so the worst behaviour
pair under any colour-blind view goes from 0.160 to 0.177 (OKLab, Machado
2009, mean of each group's coloured pixels; mobile against aggressive under
deutan goes from 0.160 to 0.185); idle frames for the player and the Admin.
Set `RSP-art/final/abstract5`. Code: steps 7 to 13 of section 6.

**Status (13 December 2026, robot set, since replaced by the abstract set above): art set v1 was finished** (`RSP-art/final/v1`):
26 tiles at 64 and 48 px plus the arrow and targeting overlays, palette-snapped,
checked (no silhouette pair at IoU 0.8, readable in greyscale and the three
colour-blind views), with provenance for every tile and a drop-in folder with a
proposed `graphics_tiles.json`. Style sheet: [art/STYLE.md](art/STYLE.md),
palette [art/palette.json](art/palette.json). The RSP LoRA (`rspsignal style.`)
is trained and tested: with a short prompt it halves stray pixels against
plain Z-Image (`RSP-art/lora/v1/README.md`). The set is wired into the game (section 6, steps 1 to 4).

History of the rounds:

1. Style sheet and palette. Rounds 0 and 1 are done (`RSP-art/round0`,
   `round1`): player, all eight enemies and the walls have picks that read at
   64 and 48 px, with walls joined by script from a top and a face texture.
   Round 2 (`RSP-art/round2`) fixed the firewall and bot and added every
   pickup, the gateway and the blind spot; a full room reads at 64 and 48 px.
   Naming the lens colour first in an enemy's subject line stops the lens
   colour drifting.
2. Codehack reshaped (by edit from round 2 seed 702), arrow and targeting
   overlays, floor variants.
5. Hand finish, checks, LoRA v1; then re-roll the weakest tiles with it.
6. Code steps 1 and 2, swap the art in, playtest at 64 and 48.
7. Code steps 3 to 7 with their art (walls, floor variants, glow, frames,
   moods).
