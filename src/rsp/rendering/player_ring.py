"""
The white ring on the floor under the player in graphics mode.

It is the one mark that always means "you". Enemies, pickups and walls between
them use every colour the palette has, and the player's halo changes colour with
its status, so neither could. Nothing else on the map may have a ring.

Pure functions (no SDL) used by TileManager and the graphics renderer; the look
is overlays.player_ring in graphics_tiles.json.
"""

import math

import numpy as np

BASE_TILE = 64  # the ring is drawn for this tile and enlarged in whole steps


def _ring_cells(tile_width: int, cfg: dict) -> tuple[float, float, int]:
    """The ring's radii across and down, in cells, and pixels per cell."""
    scale = max(1, tile_width // BASE_TILE)
    rx = tile_width / scale * cfg["width"] / 2 / cfg["cell"]
    return rx, rx * cfg["flatness"], cfg["cell"] * scale


def ring_size(tile_width: int, cfg: dict) -> tuple[int, int]:
    """Width and height in pixels of the ring for a tile, its outline included."""
    rx, ry, size = _ring_cells(tile_width, cfg)
    return 2 * math.ceil(rx + 1) * size, 2 * math.ceil(ry + 1) * size


def ring_pixels(tile_width: int, cfg: dict) -> np.ndarray:
    """RGBA ring seen at a slant, with a dark outline so it shows on any floor.

    Drawn in cells of cfg["cell"] px on a 64 px tile, to match the sprites, and
    enlarged by a whole number on bigger tiles. Compact tiles get a smaller ring
    drawn at their own size.
    """
    rx, ry, size = _ring_cells(tile_width, cfg)
    columns, rows = (pixels // size for pixels in ring_size(tile_width, cfg))
    line = cfg["line"]
    y, x = np.mgrid[0:rows, 0:columns].astype(float)
    x -= (columns - 1) / 2
    y -= (rows - 1) / 2

    def inside(grow: float) -> np.ndarray:
        return (x / (rx + grow)) ** 2 + (y / (ry + grow)) ** 2 <= 1

    band = inside(0) & ~inside(-line)
    outline = inside(1) & ~inside(-line - 1) & ~band
    cells = np.zeros((rows, columns, 4), np.uint8)
    cells[outline] = (*cfg["outline_color"], 200)
    cells[band] = (*cfg["color"], 255)
    return cells.repeat(size, axis=0).repeat(size, axis=1)


def ring_rect(tile_rect, size: tuple[int, int], cfg: dict) -> tuple[int, int, int, int]:
    """Where the ring goes: centred on the tile, cfg["height"] of the way down."""
    x, y, w, h = tile_rect
    width, height = size
    return (x + (w - width) // 2, y + round(h * cfg["height"]) - height // 2, width, height)


def ring_alpha(t: float, cfg: dict, still: bool) -> int:
    """A slow pulse between cfg["pulse_low"] and full, or steady."""
    if still:
        return 255
    wave = 0.5 + 0.5 * math.cos(2 * math.pi * t * cfg["pulse_hz"])
    return round(255 * (cfg["pulse_low"] + (1 - cfg["pulse_low"]) * wave))
