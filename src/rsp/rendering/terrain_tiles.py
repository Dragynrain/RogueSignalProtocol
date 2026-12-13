"""
Pixel-art tile helpers for graphics mode.

Pure functions (no SDL) used by TileManager and the graphics renderer:

- scale_pixels: resize a sprite for the tile size without blurring pixel art
- pick_floor_variant: choose a floor variant from the map position (stable,
  no RNG draw, so it never changes between frames or saves)
- wall_join_key / compose_wall: build a wall tile from the wall top, the
  front face strip and lit edges, depending on which neighbours are floor
"""

from collections.abc import Callable, Sequence

import numpy as np
from PIL import Image

# A source at most this many times the tile size is treated as pixel art and
# scaled by nearest neighbour; larger sources (the old 512 px art) use Lanczos.
PIXEL_ART_MAX_RATIO = 2


def scale_pixels(image: Image.Image, width: int, height: int) -> np.ndarray:
    """Return the image as an RGBA array of the given size.

    Same size: unchanged. Small pixel-art sources: nearest neighbour, so no new
    colours appear. Large sources: Lanczos.
    """
    image = image.convert("RGBA")
    if image.size != (width, height):
        if image.width <= width * PIXEL_ART_MAX_RATIO:
            resample = Image.Resampling.NEAREST
        else:
            resample = Image.Resampling.LANCZOS
        image = image.resize((width, height), resample)
    return np.array(image, dtype=np.uint8)


def pick_floor_variant(x: int, y: int, weights: Sequence[int]) -> int:
    """Index of the floor variant for map position (x, y), chosen by weight."""
    if not weights or any(w <= 0 for w in weights):
        raise ValueError(f"floor variant weights must be positive and non-empty: {weights}")
    total = sum(weights)
    # Integer hash of the position: combine, then xorshift-multiply mixing so
    # every output bit depends on every input bit.
    h = (x * 374761393 + y * 668265263) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h ^= h >> 16
    roll = h % total
    for i, w in enumerate(weights):
        if roll < w:
            return i
        roll -= w
    return len(weights) - 1


WallJoinKey = tuple[bool, bool, bool, bool]


def wall_join_key(x: int, y: int, is_wall: Callable[[int, int], bool]) -> WallJoinKey:
    """(floor below, floor above, floor left, floor right) for a wall at (x, y).

    is_wall must return True for positions outside the map, so map edges read
    as solid wall.
    """
    return (
        not is_wall(x, y + 1),
        not is_wall(x, y - 1),
        not is_wall(x - 1, y),
        not is_wall(x + 1, y),
    )


def compose_wall(
    top: np.ndarray, face: np.ndarray, key: WallJoinKey, edge_color: Sequence[int]
) -> np.ndarray:
    """Wall tile for a join key: the top, the face strip at the bottom when floor
    is below, and a 1 px edge in edge_color on each side that meets floor (side
    edges stop where the face starts)."""
    floor_below, open_above, open_left, open_right = key
    out = top.copy()
    height, width = out.shape[:2]
    face_rows = face.shape[0] if floor_below else 0
    if floor_below:
        out[height - face_rows :] = face[:, :width]
    span = height - face_rows
    edge = np.array(list(edge_color) + [255], dtype=np.uint8)
    if open_above:
        out[0, :] = edge
    if open_left:
        out[:span, 0] = edge
    if open_right:
        out[:span, width - 1] = edge
    return out
