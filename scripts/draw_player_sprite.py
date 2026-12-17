#!/usr/bin/env python3
"""
Draw the player sprite by rule, at 64 and 48 px, with its four idle frames.

A wide cut gem of light: bright rim lit from the top left, a white core, and two
trail dots below. Colours come from docs/art/palette.json. The idle frames follow
the art workspace's idle_frames.py: the core breathes and the dots take turns.

This replaces the player tile built in the art workspace, so run it again after
installing a rebuilt set:
    .venv/Scripts/python.exe scripts/draw_player_sprite.py
"""

import json
from pathlib import Path

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT = REPO_ROOT / "graphics" / "rsp"


def _palette() -> dict:
    ramps = json.loads((REPO_ROOT / "docs" / "art" / "palette.json").read_text(encoding="utf-8"))

    def rgb(ramp, i):
        return tuple(int(ramps[ramp][i][k : k + 2], 16) for k in (1, 3, 5))

    white = max((rgb(name, 0) for name, ramp in ramps.items() if isinstance(ramp, list)), key=sum)
    return {
        "outline": rgb("navy", 6),
        "light": rgb("cyan", 0),
        "rim": rgb("cyan", 1),
        "body": rgb("cyan", 2),
        "shade": rgb("cyan", 3),
        "white": white,
    }


# Everything in pixels, measured from the gem's centre
SHAPES = {
    64: {
        "centre": 27.5, "half_width": 24, "half_height": 25.5, "side": 22, "rim": 3,
        "core": (11, 14), "dots": (56, 60), "dot": 3, "outline": 2,
    },
    48: {
        "centre": 20.5, "half_width": 18.5, "half_height": 19.5, "side": 17, "rim": 2,
        "core": (8, 10), "dots": (42, 45), "dot": 2, "outline": 1,
    },
}  # fmt: skip


def draw(size: int, breathe: bool = False, dim_dot: int | None = None) -> Image.Image:
    """One frame: breathe shrinks the core, dim_dot darkens one trail dot."""
    shape, colour = SHAPES[size], _palette()
    y, x = np.mgrid[0:size, 0:size].astype(float)
    x -= (size - 1) / 2
    y -= shape["centre"]

    def gem(shrink: float) -> np.ndarray:
        w, h = shape["half_width"] - shrink, shape["half_height"] - shrink
        # A rhombus a little fuller than a straight one, with its side points cut
        rhombus = (np.abs(x) / w) ** 1.12 + (np.abs(y) / h) ** 1.12 <= 1
        return rhombus & (np.abs(x) <= shape["side"] - shrink)

    body, inner = gem(0), gem(shape["rim"])
    core_w, core_h = (c - (1 if breathe else 0) for c in shape["core"])
    core = np.abs(x) / core_w + np.abs(y) / core_h <= 1

    figure = body.copy()
    dots = []
    for top in shape["dots"]:
        rows = np.arange(size)[:, None]
        dot = (rows >= top) & (rows < top + shape["dot"]) & (np.abs(x) <= shape["dot"] / 2)
        dots.append(dot & ~body)
        figure |= dot

    outline = figure.copy()
    for _ in range(shape["outline"]):
        padded = np.pad(outline, 1)
        outline = (
            padded[1:-1, 1:-1] | padded[:-2, 1:-1] | padded[2:, 1:-1]
            | padded[1:-1, :-2] | padded[1:-1, 2:]
        )  # fmt: skip

    pixels = np.zeros((size, size, 4), np.uint8)

    def paint(mask, name):
        pixels[mask] = (*colour[name], 255)

    paint(outline, "outline")
    paint(body, "rim")
    rim = body & ~inner
    paint(rim & (x + y < -shape["half_width"] * 0.35), "light")
    paint(rim & (x + y > shape["half_width"] * 0.55), "shade")
    paint(inner, "body")
    paint(core, "white")
    for i, dot in enumerate(dots):
        paint(dot, "shade" if dim_dot == i else "rim")
    return Image.fromarray(pixels)


def main() -> None:
    for size, folder in ((64, OUT), (48, OUT / "48")):
        draw(size).save(folder / "player.png")
        for i in range(4):
            frame = draw(size, breathe=i % 2 == 1, dim_dot=1 if i < 2 else 0)
            frame.save(folder / f"player_f{i}.png")
    print("Wrote player.png and player_f0..3.png at 64 and 48 px")


if __name__ == "__main__":
    main()
