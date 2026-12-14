"""Render one scene with each graphics set (read from git) side by side.

Usage: python scripts/compare_tile_sets.py REPO OUT.png [Name=rev,Name=rev+walls@rev,...]
Each set reads graphics_tiles.json and its images at the given git revision;
"rev+walls@other" takes the wall top and face from another revision, and
the revision WORKTREE reads the files on disk; a trailing "+glow" draws
the floor glow under sprites.
Default sets: the original 512 px art, the robot set and HEAD.
"""

import io
import json
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

REPO = sys.argv[1]
OUT = sys.argv[2]
sys.path.insert(0, REPO + "/src")
from rsp.rendering.sprite_glow import glow_color, glow_pixels  # noqa: E402
from rsp.rendering.terrain_tiles import (  # noqa: E402
    compose_wall,
    pick_floor_variant,
    scale_pixels,
    wall_join_key,
)

SETS = (
    [tuple(x.split("=")) for x in sys.argv[3].split(",")]
    if len(sys.argv) > 3
    else [("Original", "2c3f2de^"), ("Robotic", "2c3f2de"), ("Abstract", "HEAD")]
)
T = 64

# '#' wall, '.' floor, ',' blind spot. Entities placed separately.
MAP = [
    "##############",
    "#....#.......#",
    "#....#..,,,..#",
    "#....#..,,,..#",
    "#............#",
    "#....####.####",
    "#....#.......#",
    "#............#",
    "#....#.......#",
    "##############",
]
ENTS = [
    (("player",), 2, 4),
    (("enemies", "Scanner"), 7, 1),
    (("enemies", "Patrol"), 11, 4),
    (("enemies", "Bot"), 7, 7),
    (("enemies", "Hunter"), 12, 6),
    (("enemies", "Virus"), 3, 7),
    (("enemies", "Inhibitor"), 1, 1),
    (("enemies", "Firewall"), 9, 5),
    (("enemies", "Admin Avatar"), 11, 8),
    (("items", "codehack"), 4, 2),
    (("items", "exploit"), 1, 8),
    (("items", "cooling_node"), 6, 2),
    (("items", "cpu_node"), 12, 1),
    (("items", "ghost_node"), 6, 8),
    (("items", "cooling_upgrade"), 3, 1),
    (("items", "cpu_upgrade"), 4, 8),
    (("items", "ram_upgrade"), 1, 5),
    (("special", "gateway"), 9, 8),
    (("special", "story_fragment"), 10, 2),
    (("special", "arrow"), 10, 4),
]
TINT = {
    ("items", "codehack"): (0, 220, 255),
    ("items", "exploit"): (255, 80, 80),
    ("special", "arrow"): (255, 200, 0),
}


def git_bytes(rev, path):
    if rev == "WORKTREE":
        with open(f"{REPO}/{path}", "rb") as f:
            return f.read()
    return subprocess.run(
        ["git", "-C", REPO, "show", f"{rev}:{path}"], capture_output=True, check=True
    ).stdout


def load(rev, f, w=T, h=T):
    with Image.open(io.BytesIO(git_bytes(rev, "graphics/" + f))) as im:
        return scale_pixels(im, w, h)


def to_img(a):
    return Image.fromarray(a)


def add_glow(img, spr, color, x, y, glow):
    """Additive glow under a sprite, as the game draws it (sprite_glow.py)."""
    m = round(T * glow["margin"])
    g = glow_pixels(np.array(spr), color, m, T * glow["sigma"], glow["peak_alpha"]).astype(int)
    light = g[..., :3] * g[..., 3:] // 255
    base = np.array(img).astype(int)
    x0, y0 = x * T - m, y * T - m
    sx0, sy0 = max(0, -x0), max(0, -y0)
    dx0, dy0 = max(0, x0), max(0, y0)
    h = min(light.shape[0] - sy0, base.shape[0] - dy0)
    w = min(light.shape[1] - sx0, base.shape[1] - dx0)
    region = base[dy0 : dy0 + h, dx0 : dx0 + w, :3]
    region += light[sy0 : sy0 + h, sx0 : sx0 + w]
    np.clip(base, 0, 255, out=base)
    return Image.fromarray(base.astype(np.uint8))


def render(spec):
    spec, glow_on = (spec[: -len("+glow")], True) if spec.endswith("+glow") else (spec, False)
    rev, _, wrev = spec.partition("+walls@")
    wrev = wrev or rev
    cfg = json.loads(git_bytes(rev, "graphics_tiles.json"))
    wcfg = json.loads(git_bytes(wrev, "graphics_tiles.json"))
    H, W = len(MAP), len(MAP[0])
    img = Image.new("RGBA", (W * T, H * T), (0, 0, 0, 255))
    terr = cfg["terrain"]
    floor = terr["floor"]
    variants = floor.get("variants")
    vimgs = (
        [to_img(load(rev, v["file"])) for v in variants]
        if variants
        else [to_img(load(rev, floor["file"]))]
    )
    blind = to_img(load(rev, terr["blind_spot"]["file"]))
    wall = wcfg["terrain"]["wall"]
    top = load(wrev, wall["file"])
    face = None
    if "face" in wall:
        with Image.open(io.BytesIO(git_bytes(wrev, "graphics/" + wall["face"]))) as fim:
            fh = max(1, round(fim.height * T / fim.width))
            face = scale_pixels(fim, T, min(fh, T))

    def is_wall(x, y):
        return not (0 <= x < W and 0 <= y < H) or MAP[y][x] == "#"

    for y, row in enumerate(MAP):
        for x, c in enumerate(row):
            if c == "#":
                tile = to_img(
                    compose_wall(top, face, wall_join_key(x, y, is_wall), wall["edge_color"])
                    if face is not None
                    else top
                )
            else:
                i = pick_floor_variant(x, y, [v["weight"] for v in variants]) if variants else 0
                img.alpha_composite(vimgs[i], (x * T, y * T))
                tile = blind if c == "," else None
            if tile is not None:
                img.alpha_composite(tile, (x * T, y * T))

    for keys, x, y in ENTS:
        entry = cfg
        for k in keys:
            entry = entry[k]
        spr = to_img(load(rev, entry["file"]))
        if entry.get("tintable") and keys in TINT:
            r, g, b = TINT[keys]
            ch = spr.split()
            spr = Image.merge(
                "RGBA",
                (
                    ch[0].point(lambda v: v * r // 255),
                    ch[1].point(lambda v: v * g // 255),
                    ch[2].point(lambda v: v * b // 255),
                    ch[3],
                ),
            )
        if glow_on:
            tint = TINT.get(keys, (255, 255, 255)) if entry.get("tintable") else None
            color = tint or glow_color(np.array(spr))
            img = add_glow(img, spr, color, x, y, cfg["glow"])
        img.alpha_composite(spr, (x * T, y * T))
    return img


panels = [(name, render(rev)) for name, rev in SETS]
pw, ph = panels[0][1].size
label_h = 56
sheet = Image.new(
    "RGB", (pw * len(panels) + 40 * (len(panels) + 1), ph + label_h + 40), (18, 18, 24)
)
try:
    font = ImageFont.truetype(REPO + "/KreativeSquare.ttf", 36)
except OSError:
    font = ImageFont.load_default()
d = ImageDraw.Draw(sheet)
for i, (name, im) in enumerate(panels):
    x0 = 40 + i * (pw + 40)
    d.text((x0, 12), name, fill=(230, 230, 230), font=font)
    sheet.paste(im.convert("RGB"), (x0, label_h))
    im.convert("RGB").save(
        OUT.replace(".png", f"_{name.lower().replace(' ', '_').replace('+', 'plus')}.png")
    )
sheet.save(OUT)
print("saved", OUT, sheet.size)
