"""
Floor glow for graphics-mode sprites.

Pure functions (no SDL) used by TileManager and the graphics renderer. A glow
is a halo in the sprite's own colour around its silhouette, in an image
padded by a margin on every side so it can spill onto the neighbouring
tiles. The renderer draws it under the sprite with additive
blending, so programs read as light on the dark floor.
"""

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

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
    """The mask with its enclosed holes filled (4-connected flood from the border)."""
    padded = np.pad(mask.astype(np.uint8) * 255, 1)
    image = Image.fromarray(
        padded
    ).copy()  # fromarray images are read-only; floodfill would do nothing
    ImageDraw.floodfill(image, (0, 0), 128)
    return (np.asarray(image) != 128)[1:-1, 1:-1]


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


def glow_dest(tile_rect: tuple[int, int, int, int], margin: int) -> tuple[int, int, int, int]:
    """Where a glow is drawn: the tile rect grown by margin on every side."""
    x, y, w, h = tile_rect
    return (x - margin, y - margin, w + 2 * margin, h + 2 * margin)
