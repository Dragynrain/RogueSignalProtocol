"""
Rules for graphics-mode overlays.

Pure functions (no SDL) used by the graphics renderer: merging enemy vision
cones so overlaps never stack, the halo tint that shows an enemy's alert state,
the size and fade of movement-prediction arrows, and the trace vignette.
"""

import math
from collections.abc import Iterable

from rsp.entities.enums import EnemyState

Color = tuple[int, int, int]
Tile = tuple[int, int]


def vision_rank(state: EnemyState) -> int:
    """How urgent a cone is: hostile 2, alert 1, anything else 0."""
    if state == EnemyState.HOSTILE:
        return 2
    if state == EnemyState.ALERT:
        return 1
    return 0


def merge_vision_cones(cones: Iterable[tuple[int, Color, Iterable[Tile]]]) -> dict[Tile, Color]:
    """One colour per tile from many cones (rank, colour, tiles): where cones
    overlap, the most urgent one wins, so overlapping cones never add up."""
    best: dict[Tile, tuple[int, Color]] = {}
    for rank, color, tiles in cones:
        for tile in tiles:
            if tile not in best or rank > best[tile][0]:
                best[tile] = (rank, color)
    return {tile: color for tile, (_, color) in best.items()}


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


def arrow_brightness(step: int, fade: list[float]) -> float:
    """Brightness of the arrow `step` moves ahead (0 is the next move); steps past
    the list keep its last value."""
    return fade[min(step, len(fade) - 1)]
