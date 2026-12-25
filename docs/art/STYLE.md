# Art: graphics-mode style sheet

Rules for the graphics-mode sprites. The pipeline, raw art and scripts live
outside the repo in `D:\Projects\RSP-art` (its `README.md` says how to run
each step); this sheet is what any new tile must follow. Plan and status:
[../ART_PLAN.md](../ART_PLAN.md).

## 1. Direction

**Abstract cyberspace: glowing constructs of light and data.** Nothing is a
robot, a person or a creature. Near-black navy floor with a faint teal grid,
walls as dark riveted navy blocks with cyan lit edges, every program a glowing geometric
shape with a dark navy outline. Art is drawn bright enough to read on the dark
floor; darker moods come from palette ramps, not a second art set. (The earlier
robot direction is kept in history at commit `2c3f2de`; its walls are the
ones in use, see section 7 of ART_PLAN.md.)

## 2. Construction

- **Enemies are geometric constructs, one silhouette each**, coloured by
  behaviour from `help_content.py`: yellow for static (Scanner: concentric
  radar rings; Firewall: a wide honeycomb barrier), orange for mobile (Patrol: a
  hollow wireframe cube on its corner, edges only; Bot: an octagon gem with an
  orbiting ring), red for aggressive (Hunter: a wireframe star or arrowhead;
  Virus: a spiky cluster; Inhibitor: crossed rings around a core; Admin Avatar:
  a large gem with a gold shard crown).
- **The player** is a wide cut gem of cyan light with a white core and a short
  pixel trail: the only cyan figure on the map, and bolder than any other
  non-boss figure. It stands in a white ring.
- **Pickups come in two families**, in their glyph-mode resource colours
  (`game_rules.json`: cooling teal, CPU red, RAM cornflower blue, ghost violet,
  gateway gold). Nodes share one flat rhombus platform of light with their symbol
  floating above, not on a pole (cooling snowflake, CPU chip with pins, ghost
  hollow diamond); upgrades are small crystal tokens or glyphs.
- **The gateway** is a round gold portal of swirling light, so it never reads
  as the Admin.
- **Tinted items are white** (codehack chevron glyph, exploit shard, arrow,
  targeting cursor), because the game colours them with `color_mod`. The data
  fragment, a broken glass shard, is white too: graphics mode draws it
  untinted inside a rainbow box.
- **Behaviour groups must differ in lightness, not hue alone.** Orange (mobile)
  and red (aggressive) are kept apart by lightness: bodies in orange1 or
  orange2, reds no lighter than red1 (red0 coral only on the Admin), checked
  under Machado 2009 protan, deutan and tritan simulations.
- **Every silhouette must be its own.** No two non-terrain tiles may overlap
  0.8 or more by IoU, at 64 and at 48 px (ACSVM `kitcheck.py` compares figures
  only; check every pair of sprite alpha masks too). Small tokens and the
  shared node platform collide easily: their cut sizes were tuned (codehack 42,
  cooling upgrade 40, CPU upgrade 50, RAM upgrade 54, exploit 54, fragment 50,
  cooling node 54, ghost node 52 px).
- **Walls are drawn by rule**, never generated: generated wall textures kept
  growing figures and icons.

- **The player's ring** (`player_ring.py`, `overlays.player_ring`) is a white ring
  on the floor under the player. It always means "you", so it never changes
  colour and nothing else may have a ring.
- **The player tile is drawn by `scripts/draw_player_sprite.py`** in this repo, not
  by the art workspace. Run it again after installing a rebuilt set, or the old
  narrow player comes back.

## 3. Rendering

64 px tiles drawn at 1:1, and a separate 48 px set for compact mode. Large windows draw both
at whole multiples (2x at 4K; `TileDimensionCalculator.pixel_scale`), never at a
fraction, so pixels stay even. Flat cel
shading in two or three tones, light from the top left, a 1 px dark navy
outline. (The robot set added a 1 px lit rim in the behaviour colour; the
abstract constructs glow on their own and take no rim.) In the game each
sprite also gets a halo in its own colour (`glow` in `graphics_tiles.json`,
`src/rsp/rendering/sprite_glow.py`): additive, brightest at the silhouette
edge, nothing inside the shape, so art needs no glow of its own. The halo
also carries state: an alert, hostile or disabled enemy's halo takes the state
colour, and the player's takes its status colour. Enemy art uses the same
yellow, orange and red as the states, so the halo is only the second cue: a
badge in the top right corner of the tile (`?` alert, `!` hostile, pause bars
disabled, none when unaware; `state_markers.py`) is the first. Vision cones and
targeting zones are drawn under the sprites, stronger the more urgent the
state, with an edge where they meet open floor (`overlays`). The Admin, which
always sees the player, has no cone; the info panel says so instead. Zones leave
out walls the player knows about. The aiming cursor is white when the shot
works, gray when it would fail and red when it would hit the player
(`src/rsp/utils/targeting.py`). Pickups share one
pale halo (`pickup_tint`), so red or orange ones are not read as enemies; code
hacks add one to six pips per colour. Damage shows as a white bar and a rising
number (`hit_feedback.py`), never as a tint on the sprite. Movement arrows are joined
by dots, so a path can be told from one that crosses it, and shrink into the
corner of a pickup's tile so the pickup stays visible (`arrows.on_pickup`). The Reduced Motion setting stills halos, idle frames and the
trace frame, and High-Vis Cones uses `vision_cones_high_contrast`.
The player and the Admin have four idle frames (`*_f0..3.png`), drawn
by rule from the finished tile in the art workspace (`idle_frames.py`). Each
network tints the terrain and recolours the walls' lit edges (`moods`).
Colours come only from
[palette.json](palette.json) (12 ramps, the shadow ramp, and the blind spot's blind ramp). Hand fixes are data: `edits.json` in the art workspace, applied on every rebuild; the 48 px set's outline and lit rim are redrawn by rule after the shrink.

## 4. Framing

| Group | Framing |
| --- | --- |
| Figures and machines | Front view, slightly from above, feet or base on the bottom row but one |
| Objects | Front view tilted slightly from above, centred |
| Floating things | Centred, floating, whole object visible |
| Floor, blind spot | Fills the tile edge to edge, seen straight from above |
| Walls | A top texture; a wall with floor below shows a front face strip under it, and a cyan 1 px edge where wall meets floor (drawn by script, no extra art per join) |

## 5. Generation

Z-Image Turbo (FP8 mix), 8 steps, CFG 1, 1024 px, on flat bright green, with the
abstract LoRA v2 (`rspabstract-v2`) and the FULL style prompt (the abstract LoRA
tested best that way, unlike the robot LoRA). Run plain Z-Image beside it in
every round: the LoRA turns wireframe subjects solid.
Prompt: `rspabstract style. <style line> Wireframe geometry: <subject line> <framing line> <background line>`,
with the style line from round 7's subjects in the art workspace. Edits (add a
part, change one property) with Qwen-Image-Edit 2511. Never black backgrounds
(the model rings dark subjects with a white sticker border) and never magenta
(the palette uses violet). No FLUX.1 dev (licence forbids training on outputs).

Every tile's model, LoRA, seed, prompt and edits are recorded in the set's
`provenance.json`.
