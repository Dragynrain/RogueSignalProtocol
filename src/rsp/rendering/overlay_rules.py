"""
Rules for graphics-mode overlays.

Pure functions (no SDL) used by the graphics renderer: merging enemy vision
cones so overlaps never stack, the edges of cones and targeting zones, the halo tint that shows an enemy's alert state,
the size and fade of movement-prediction arrows, and the trace vignette.
"""

import math
from collections.abc import Callable, Iterable

from rsp.entities.enums import EnemyState

Color = tuple[int, int, int]
Tile = tuple[int, int]
Rect = tuple[int, int, int, int]
Sides = tuple[bool, bool, bool, bool]


def vision_rank(state: EnemyState) -> int:
    """How urgent a cone is: hostile 2, alert 1, anything else 0."""
    if state == EnemyState.HOSTILE:
        return 2
    if state == EnemyState.ALERT:
        return 1
    return 0


def merge_vision_cones(
    cones: Iterable[tuple[int, Color, Iterable[Tile]]],
) -> dict[Tile, tuple[int, Color]]:
    """One (rank, colour) per tile from many cones (rank, colour, tiles): where
    cones overlap, the most urgent one wins, so overlapping cones never add up."""
    best: dict[Tile, tuple[int, Color]] = {}
    for rank, color, tiles in cones:
        for tile in tiles:
            if tile not in best or rank > best[tile][0]:
                best[tile] = (rank, color)
    return best


def open_sides(tile: Tile, is_open: Callable[[Tile], bool]) -> Sides:
    """Which sides of a tile (above, below, left, right) have an open neighbour."""
    x, y = tile
    return (is_open((x, y - 1)), is_open((x, y + 1)), is_open((x - 1, y)), is_open((x + 1, y)))


def edge_strips(rect: Rect, sides: Sides, width: int) -> list[Rect]:
    """Strips of the given width just inside rect along each of its open sides."""
    x, y, w, h = rect
    strips = ((x, y, w, width), (x, y + h - width, w, width))
    strips += ((x, y, width, h), (x + w - width, y, width, h))
    return [strip for strip, is_open in zip(strips, sides, strict=True) if is_open]


def halo_tint(state: EnemyState, disabled_turns: int, state_colors: dict) -> Color | None:
    """The colour an enemy's halo takes to show its state, or None to keep the
    halo in the sprite's own colour (unaware). Disabled wins over any state."""
    if disabled_turns > 0:
        return state_colors["disabled"]
    if state == EnemyState.HOSTILE:
        return state_colors["hostile"]
    if state == EnemyState.ALERT:
        return state_colors["alert"]
    return None


def trace_vignette_alpha(trace: float, t: float, cfg: dict) -> int:
    """Alpha of the red frame around the map view: 0 below cfg["start"] trace,
    growing to cfg["max_alpha"] at 100, and pulsing between cfg["pulse_low"] of
    that and all of it at cfg["pulse_hz"]."""
    start = cfg["start"]
    if trace < start:
        return 0
    level = min(1.0, (trace - start) / max(1e-9, 100 - start))
    wave = 0.5 + 0.5 * math.sin(2 * math.pi * t * cfg["pulse_hz"])
    pulse = cfg["pulse_low"] + (1.0 - cfg["pulse_low"]) * wave
    return round(cfg["max_alpha"] * level * pulse)


def vignette_bands(
    rect: tuple[int, int, int, int], alpha: int, width: int
) -> list[tuple[tuple[int, int, int, int], int]]:
    """Nested 1 px outlines (rect, alpha) from the edge of rect inward, width of
    them, fading linearly so the frame is brightest at the edge."""
    if alpha <= 0 or width <= 0:
        return []
    x, y, w, h = rect
    return [
        ((x + i, y + i, w - 2 * i, h - 2 * i), round(alpha * (width - i) / width))
        for i in range(width)
    ]


def arrow_rect(tile_rect: tuple[int, int, int, int], scale: float) -> tuple[int, int, int, int]:
    """A movement-prediction arrow's rect: the tile scaled by scale, centred."""
    x, y, w, h = tile_rect
    aw, ah = round(w * scale), round(h * scale)
    return (x + (w - aw) // 2, y + (h - ah) // 2, aw, ah)


def corner_arrow_rect(
    tile_rect: tuple[int, int, int, int], scale: float
) -> tuple[int, int, int, int]:
    """An arrow on a pickup's tile: scaled down into the top left corner, so the
    pickup in the middle stays visible (its pips are bottom right)."""
    x, y, w, h = tile_rect
    return (x, y, round(w * scale), round(h * scale))


def arrow_step(step: int, values: list[float]) -> float:
    """The value for the arrow `step` moves ahead (0 is the next move); steps past
    the list keep its last value."""
    return values[min(step, len(values) - 1)]


def arrow_color(color: Color, step: int, cfg: dict) -> Color:
    """An arrow's colour: the enemy's state colour lightened toward white, so it
    shows on a cone of the same colour, and dimmer with each step ahead."""
    light, fade = cfg["lighten"], arrow_step(step, cfg["fade"])
    return tuple(int((c + (255 - c) * light) * fade) for c in color)


def path_dots(start: Rect, end: Rect, size: float) -> list[Rect]:
    """Two square dots between the centres of two tiles, size a fraction of the
    tile width. They join the arrows of a path, which would otherwise be easy to
    give to the wrong enemy where paths cross."""
    side = max(2, round(start[2] * size))
    ax, ay = start[0] + start[2] / 2, start[1] + start[3] / 2
    bx, by = end[0] + end[2] / 2, end[1] + end[3] / 2
    return [
        (
            round(ax + (bx - ax) * share - side / 2),
            round(ay + (by - ay) * share - side / 2),
            side,
            side,
        )
        for share in (0.42, 0.58)
    ]


def health_bar_rects(tile_rect: Rect, share: float, height: float) -> tuple[Rect, Rect]:
    """(back, fill) of a damaged enemy's health bar along the bottom of its tile.
    height is a fraction of the tile; the fill is share of the width inside a
    1 px border, and at least 1 px while the enemy lives."""
    x, y, w, h = tile_rect
    inset, bar_height = w // 8, max(4, round(h * height))
    back = (x + inset, y + h - bar_height, w - 2 * inset, bar_height)
    inner = back[2] - 2
    width = max(1, min(inner, round(inner * share)))
    return back, (back[0] + 1, back[1] + 1, width, bar_height - 2)
