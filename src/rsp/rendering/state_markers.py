"""
Small shape cues for graphics mode: enemy state badges and code hack pips.

A small badge in the top right corner of an enemy's tile: "?" when alert, "!"
when hostile, pause bars when disabled, nothing when unaware. The halo shows the
same state by colour, but enemy sprites use the same yellow, orange and red, so
the shape is what tells the states apart.

Code hacks carry one to six white pips in the bottom right corner, one count per
colour, because some of the colours look alike to colour-blind players.

Pure functions (no SDL) used by TileManager and the graphics renderer.
"""

import numpy as np

from rsp.entities.enums import EnemyState

# 3x5 glyphs; the badge adds one cell of dark plate and one of border all round.
GLYPHS = {
    "alert": ("##.", "..#", ".#.", "...", ".#."),
    "hostile": (".#.", ".#.", ".#.", "...", ".#."),
    "disabled": ("#.#", "#.#", "#.#", "#.#", "#.#"),
}
MARKER_KINDS = tuple(GLYPHS)
COLUMNS, ROWS = 7, 9

PLATE = (9, 9, 30)
WHITE = (255, 255, 255)


def marker_kind(state: EnemyState, disabled_turns: int) -> str | None:
    """Which marker an enemy carries, or None while unaware. Disabled wins."""
    if disabled_turns > 0:
        return "disabled"
    if state == EnemyState.HOSTILE:
        return "hostile"
    if state == EnemyState.ALERT:
        return "alert"
    return None


def marker_cell(tile_height: int, scale: float) -> int:
    """Pixels per badge cell, whole so the badge stays sharp; the badge is about
    scale of the tile high."""
    return max(1, round(tile_height * scale / ROWS))


def marker_rect(tile_rect: tuple[int, int, int, int], scale: float) -> tuple[int, int, int, int]:
    """Where the badge is drawn: the top right corner of the tile."""
    x, y, w, h = tile_rect
    cell = marker_cell(h, scale)
    return (x + w - COLUMNS * cell, y, COLUMNS * cell, ROWS * cell)


def marker_pixels(kind: str, cell: int, color: tuple[int, int, int]) -> np.ndarray:
    """RGBA badge: a white glyph on a dark plate with a border in color."""
    cells = np.zeros((ROWS, COLUMNS, 4), np.uint8)
    cells[:] = (*color, 255)
    cells[1:-1, 1:-1, :3] = PLATE
    glyph = np.array([[c == "#" for c in row] for row in GLYPHS[kind]])
    cells[2:-2, 2:-2, :3][glyph] = WHITE
    return cells.repeat(cell, axis=0).repeat(cell, axis=1)


# Code hack colours in pip order: crimson has one pip, silver six.
CODE_HACK_COLORS = ("crimson", "azure", "emerald", "golden", "violet", "silver")
PIPS = (
    ("...", ".#.", "..."),
    ("#..", "...", "..#"),
    ("#..", ".#.", "..#"),
    ("#.#", "...", "#.#"),
    ("#.#", ".#.", "#.#"),
    ("#.#", "#.#", "#.#"),
)
PIP_GRID = 7  # pips sit on every other cell, inside a one-cell plate border


def pip_cell(tile_height: int, scale: float) -> int:
    """Pixels per pip cell, whole so the pips stay sharp."""
    return max(1, round(tile_height * scale / PIP_GRID))


def pip_rect(tile_rect: tuple[int, int, int, int], scale: float) -> tuple[int, int, int, int]:
    """Where the pips are drawn: the bottom right corner of the tile."""
    x, y, w, h = tile_rect
    size = PIP_GRID * pip_cell(h, scale)
    return (x + w - size, y + h - size, size, size)


def pip_pixels(color_name: str, cell: int) -> np.ndarray:
    """RGBA pips for a code hack colour: white on a dark plate."""
    cells = np.zeros((PIP_GRID, PIP_GRID, 4), np.uint8)
    cells[:] = (*PLATE, 255)
    rows = PIPS[CODE_HACK_COLORS.index(color_name)]
    for row, line in enumerate(rows):
        for column, mark in enumerate(line):
            if mark == "#":
                cells[1 + 2 * row, 1 + 2 * column, :3] = WHITE
    return cells.repeat(cell, axis=0).repeat(cell, axis=1)
