# Art: graphics-mode style sheet

Rules for the graphics-mode sprites. The pipeline, raw art and scripts live
outside the repo in `D:\Projects\RSP-art` (its `README.md` says how to run
each step); this sheet is what any new tile must follow. Plan and status:
[../ART_PLAN.md](../ART_PLAN.md).

## 1. Direction

**Dark grid, neon programs.** Near-black navy floor with a faint teal grid,
walls as raised navy blocks with a lit cyan edge, every program a dark steel
machine with glowing accents. Art is drawn bright enough to read on the dark
floor; darker moods come from palette ramps, not a second art set.

## 2. Construction

- **Security programs share one chassis**: a hexagonal dark steel core with one
  round lens. The shell names the role: antennas (Scanner), a wide armoured
  barrier (Firewall), a round body on legs with a lamp (Patrol), a low dome with
  side brushes (Bot), spider legs (Hunter), a spiked ball (Virus), clamps and a
  ring (Inhibitor), a tall armoured knight with a crown and cape (Admin Avatar).
- **The lens carries the behaviour colour** from `help_content.py`: yellow for
  static (Scanner, Firewall), orange for mobile (Patrol, Bot), red for
  aggressive (Hunter, Virus, Inhibitor, Admin). Name the lens colour first in a
  prompt, or the model draws it white or cyan.
- **The player** is a slim figure in a light grey suit with cyan lines and a
  cyan visor: the brightest figure on the map.
- **Pickups are objects in their resource colour**, matching glyph mode
  (`game_rules.json`): cooling teal, CPU red, RAM cornflower blue, ghost violet,
  gateway gold. Nodes stand on a pylon; upgrades are loose objects.
- **Tinted items are white** (codehack diskette, exploit crystal, arrow,
  targeting cursor), because the game colours them with `color_mod`. The data
  fragment is white too: graphics mode draws it untinted inside a rainbow box.
- **Every silhouette must be its own.** No two non-terrain tiles may overlap
  0.8 or more by IoU (ACSVM `kitcheck.py`). Small square pickups collided
  until the CPU upgrade was tilted and the fragment became a torn shard.

## 3. Rendering

64 px tiles drawn at 1:1, and a separate 48 px set for compact mode. Flat cel
shading in two or three tones, light from the top left, a 1 px dark navy
outline, and a 1 px lit rim in the behaviour colour on the top and left outer
edge of figures (added in processing, never prompted). Colours come only from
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

Z-Image Turbo (FP8 mix), 8 steps, CFG 1, 1024 px, on flat bright green, with
the RSP LoRA and a short prompt:
`rspsignal style. <subject line> <framing line> On a plain flat solid bright green background.`
Edits (add a part, change one property) with Qwen-Image-Edit 2511 from the
nearest existing picture. Never black backgrounds (the model rings dark
subjects with a white sticker border) and never magenta (the palette uses
violet). No FLUX.1 dev (licence forbids training on outputs).

Every tile's model, LoRA, seed, prompt and edits are recorded in the set's
`provenance.json`.
