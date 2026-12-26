"""
Hit feedback for graphics mode: numbers that rise from whoever lost or gained
CPU, and a flash round the map when the player is hit.

Damage comes from many places (enemies, exploits, heat, viruses), so nothing
there has to report it: Player and Enemy record each CPU change as it happens
(entities/cpu_changes.py), and the renderer hands HitFeedback the game once per
frame to turn the changes since the last frame into numbers. A change older
than a number's lifetime (made while another screen was up) is dropped.

No SDL here; graphics.py draws the result.
"""

from dataclasses import dataclass

from rsp.entities import cpu_changes
from rsp.entities.base import Colors

NUMBER_SECONDS = 0.9
FLASH_SECONDS = 0.35

# 3x5 pixel glyphs, in the style of the state badges (state_markers.py).
_GLYPHS = {
    "0": ("###", "#.#", "#.#", "#.#", "###"),
    "1": (".#.", "##.", ".#.", ".#.", "###"),
    "2": ("###", "..#", "###", "#..", "###"),
    "3": ("###", "..#", ".##", "..#", "###"),
    "4": ("#.#", "#.#", "###", "..#", "..#"),
    "5": ("###", "#..", "###", "..#", "###"),
    "6": ("###", "#..", "###", "#.#", "###"),
    "7": ("###", "..#", "..#", ".#.", ".#."),
    "8": ("###", "#.#", "###", "#.#", "###"),
    "9": ("###", "#.#", "###", "..#", "###"),
    "-": ("...", "...", "###", "...", "..."),
    "+": ("...", ".#.", "###", ".#.", "..."),
}


@dataclass
class Hit:
    """A number over a map tile. progress runs from 0 (new) to 1 (gone)."""

    text: str
    color: tuple[int, int, int]
    x: int
    y: int
    start: float
    progress: float = 0.0


def number_cells(text: str) -> tuple[list[tuple[int, int]], int]:
    """The lit (column, row) cells of a signed number, and its width in cells."""
    cells = [
        (4 * i + column, row)
        for i, char in enumerate(text)
        for row, line in enumerate(_GLYPHS[char])
        for column, mark in enumerate(line)
        if mark == "#"
    ]
    return cells, 4 * len(text) - 1


class HitFeedback:
    """Turns CPU changes between frames into numbers and a flash."""

    def __init__(self):
        self._run = None  # (player, level): changes are not shown across these
        self._hits: list[Hit] = []
        self._flash_start = float("-inf")

    def observe(self, game, now: float) -> None:
        """Turn the CPU changes since the last call into numbers and a flash."""
        player = game.player
        run = (id(player), game.level)
        changes = cpu_changes.drain()
        if run != self._run:
            # A new run or level: its setup is not a hit
            self._hits.clear()
            self._flash_start = float("-inf")
            self._run = run
            return
        for change in changes:
            if now - change.time >= NUMBER_SECONDS:
                continue  # made away from the map: too late to show
            if change.entity is player:
                color = Colors.RED if change.delta < 0 else Colors.GREEN
                self._hits.append(Hit(f"{change.delta:+d}", color, change.x, change.y, now))
                if change.delta < 0:
                    self._flash_start = now
            elif change.delta < 0 and player.can_see_enemy(change.entity, game.game_map):
                self._hits.append(
                    Hit(f"{change.delta:d}", Colors.PURE_WHITE, change.x, change.y, now)
                )

    def active(self, now: float) -> list[Hit]:
        """The numbers still showing, with their progress; drops the rest."""
        self._hits = [h for h in self._hits if now - h.start < NUMBER_SECONDS]
        for hit in self._hits:
            hit.progress = max(0.0, (now - hit.start) / NUMBER_SECONDS)
        return list(self._hits)

    def player_flash(self, now: float) -> float:
        """Strength of the flash, from 1 at the hit down to 0."""
        return max(0.0, min(1.0, 1 - (now - self._flash_start) / FLASH_SECONDS))
