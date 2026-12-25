"""
Floor glow and idle motion for graphics-mode sprites.

Pure functions (no SDL) used by TileManager and the graphics renderer. A glow
is a halo in the sprite's own colour around its silhouette, in an image
padded by a margin on every side so it can spill onto the neighbouring
tiles. The renderer draws it under the sprite with additive
blending, so programs read as light on the dark floor.
"""

import math

import numpy as np
from PIL import Image, ImageFilter

WHITE = (255, 255, 255)

# Pixels below this HSV saturation count as grey (outline, white core).
MIN_SATURATION = 0.25
# Share of the most colourful pixels averaged into the glow colour.
TOP_SHARE = 0.3


def glow_color(sprite: np.ndarray) -> tuple[int, int, int]:
    """The sprite's main colour at full brightness: the mean of its most
    saturated, brightest opaque pixels. White for grey or empty sprites."""
    opaque = sprite[..., 3] > 0
    if not opaque.any():
        return WHITE
    rgb = sprite[opaque][:, :3].astype(float) / 255
    hi, lo = rgb.max(axis=1), rgb.min(axis=1)
    saturation = np.where(hi > 0, (hi - lo) / np.maximum(hi, 1e-9), 0)
    colourful = saturation >= MIN_SATURATION
    if not colourful.any():
        return WHITE
    score = np.where(colourful, saturation * hi, -1)
    count = max(1, int(colourful.sum() * TOP_SHARE))
    mean = rgb[np.argsort(score)[-count:]].mean(axis=0)
    mean = mean / mean.max()
    return tuple(int(round(c * 255)) for c in mean)


def filled_silhouette(mask: np.ndarray) -> np.ndarray:
    """The mask with its enclosed holes filled: everything the outside cannot
    reach through 4-connected empty pixels. A NumPy flood from a one-pixel
    border, growing a step at a time (a PIL flood fill gave the same result
    about ten times slower, a hitch on the first frame halos are built)."""
    empty = np.pad(~mask.astype(bool), 1, constant_values=True)
    outside = np.zeros_like(empty)
    outside[0, :] = outside[-1, :] = outside[:, 0] = outside[:, -1] = True
    while True:
        grown = outside.copy()
        grown[1:, :] |= outside[:-1, :]
        grown[:-1, :] |= outside[1:, :]
        grown[:, 1:] |= outside[:, :-1]
        grown[:, :-1] |= outside[:, 1:]
        grown &= empty
        if np.array_equal(grown, outside):
            return ~outside[1:-1, 1:-1]
        outside = grown


def glow_pixels(
    sprite: np.ndarray, color: tuple[int, int, int], margin: int, sigma: float, peak_alpha: int
) -> np.ndarray:
    """RGBA glow for a sprite: (h + 2*margin, w + 2*margin), every pixel in
    color. Alpha is a halo outside the sprite's filled silhouette: peak_alpha at
    the edge, fading with the blur. Inside the silhouette, holes included, it
    is 0, so hollow shapes stay dark inside."""
    filled = np.pad(filled_silhouette(sprite[..., 3] > 0), margin)
    blurred = np.asarray(
        Image.fromarray(filled.astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(sigma)),
        dtype=float,
    )
    halo = np.where(filled, 0.0, blurred)
    out = np.zeros(filled.shape + (4,), np.uint8)
    out[..., :3] = color
    if halo.max() > 0:
        out[..., 3] = np.round(halo / halo.max() * peak_alpha).astype(np.uint8)
    return out


def glow_pulse(t: float, x: int, y: int, hz: float, low: float) -> float:
    """Brightness of a glow at time t (seconds): a slow sine between low and 1.0.
    x, y set the phase, so neighbours breathe out of step: the map position for
    a fixed sprite, but an id for one that moves, or it would jump each step. hz 0 turns the pulse off (always 1.0).
    """
    if hz <= 0:
        return 1.0
    phase = ((x * 374761393 + y * 668265263) & 0xFFFF) / 0x10000
    wave = 0.5 + 0.5 * math.sin(2 * math.pi * (t * hz + phase))
    return low + (1.0 - low) * wave


def glow_dest(tile_rect: tuple[int, int, int, int], margin: int) -> tuple[int, int, int, int]:
    """Where a glow is drawn: the tile rect grown by margin on every side."""
    x, y, w, h = tile_rect
    return (x - margin, y - margin, w + 2 * margin, h + 2 * margin)


def frame_index(t: float, count: int, fps: float, x: int, y: int) -> int:
    """Which of count idle frames to show at time t (seconds), at fps frames a
    second. x, y set the phase as in glow_pulse, so two animated sprites do not
    move in step."""
    if count <= 1:
        return 0
    phase = ((x * 374761393 + y * 668265263) & 0xFFFF) / 0x10000
    return int(t * fps + phase * count) % count
