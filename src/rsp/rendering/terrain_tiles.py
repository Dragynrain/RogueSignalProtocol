"""
Pixel-art tile helpers for graphics mode.

Pure functions (no SDL) used by TileManager and the graphics renderer:

- scale_pixels: resize a sprite for the tile size without blurring pixel art
- pick_floor_variant: choose a floor variant from the map position (stable,
  no RNG draw, so it never changes between frames or saves)
- wall_join_key / compose_wall: build a wall tile from the wall top, the
  front face strip and lit edges, depending on which neighbours are floor
- blind_join_key / compose_blind_spot: a blind spot tile dithered into floor
  on each side that meets floor
- unexplored_pattern: faint static for map tiles not yet explored
- recolour_lit: give a wall face's lit band another colour (network moods)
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


# 4x4 ordered-dither thresholds (Bayer), 0..15.
BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])

BlindJoinKey = tuple[bool, bool, bool, bool]


def blind_join_key(
    x: int, y: int, is_blind: Callable[[int, int], bool], is_wall: Callable[[int, int], bool]
) -> BlindJoinKey:
    """(floor below, floor above, floor left, floor right) for a blind spot at
    (x, y): a side is open when its neighbour is plain floor, not blind spot or
    wall. is_wall must be True outside the map."""

    def floor(nx: int, ny: int) -> bool:
        return not is_wall(nx, ny) and not is_blind(nx, ny)

    return (floor(x, y + 1), floor(x, y - 1), floor(x - 1, y), floor(x + 1, y))


def compose_blind_spot(
    blind: np.ndarray, floor: np.ndarray, key: BlindJoinKey, band: int
) -> np.ndarray:
    """Blind spot tile whose open sides (key, as blind_join_key) dither into the
    floor over band pixels: mostly floor at the edge, all blind spot past the
    band. Ordered dither, so only the two tiles' own pixels appear."""
    below, above, left, right = key
    height, width = blind.shape[:2]
    ys, xs = np.mgrid[0:height, 0:width]
    far = band + height + width
    dist = np.full((height, width), far)
    if above:
        dist = np.minimum(dist, ys)
    if below:
        dist = np.minimum(dist, height - 1 - ys)
    if left:
        dist = np.minimum(dist, xs)
    if right:
        dist = np.minimum(dist, width - 1 - xs)
    floor_share = np.clip((band - dist) / (band + 1), 0, 1)
    use_floor = BAYER4[ys % 4, xs % 4] < floor_share * 16
    out = blind.copy()
    out[use_floor] = floor[use_floor]
    return out


def unexplored_pattern(
    width: int,
    height: int,
    base: Sequence[int],
    dot: Sequence[int],
    density: float,
    seed: int,
) -> np.ndarray:
    """Opaque tile of base colour with a sparse scatter of dot pixels (about
    density of them), the same for the same seed."""
    rng = np.random.default_rng(seed)
    out = np.zeros((height, width, 4), np.uint8)
    out[..., :3] = base
    out[..., 3] = 255
    out[rng.random((height, width)) < density, :3] = dot
    return out


# Pixels this close (RGB distance) to the lit colour count as part of the lit band.
LIT_DISTANCE = 110


def recolour_lit(pixels: np.ndarray, lit: Sequence[int], new: Sequence[int]) -> np.ndarray:
    """Pixels close to the lit colour take the new colour, scaled by how bright
    they are next to the lit colour, so a two-tone lit band stays two-tone.
    Every other pixel is unchanged."""
    lit_rgb = np.array(lit, float)
    if tuple(lit) == tuple(new):
        return pixels
    out = pixels.copy()
    rgb = pixels[..., :3].astype(float)
    near = np.linalg.norm(rgb - lit_rgb, axis=-1) <= LIT_DISTANCE
    scale = rgb.sum(axis=-1) / lit_rgb.sum()
    recoloured = np.clip(np.array(new, float) * scale[..., None], 0, 255).round().astype(np.uint8)
    out[near, :3] = recoloured[near]
    return out
