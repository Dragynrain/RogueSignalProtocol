"""
Hit feedback for graphics mode: numbers that rise from whoever lost or gained
CPU, and a flash round the map when the player is hit.

Damage comes from many places (enemies, exploits, heat, viruses), so nothing
there has to report it: the renderer shows HitFeedback the game once per frame,
and it compares each CPU value with the one from the frame before.

No SDL here; graphics.py draws the result.
"""

from dataclasses import dataclass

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
        self._run = None  # (player, level): CPU is not compared across these
        self._player_cpu = 0
        self._enemy_cpu: dict = {}
        self._hits: list[Hit] = []
        self._flash_start = float("-inf")

    def observe(self, game, now: float) -> None:
        """Compare the game's CPU values with those of the last call."""
        player = game.player
        run = (id(player), game.level)
        enemy_cpu = {enemy.id: enemy.cpu for enemy in game.enemies}
        if run == self._run:
            change = int(player.cpu) - int(self._player_cpu)
            if change:
                color = Colors.RED if change < 0 else Colors.GREEN
                self._hits.append(Hit(f"{change:+d}", color, player.x, player.y, now))
            if change < 0:
                self._flash_start = now
            for enemy in game.enemies:
                loss = int(self._enemy_cpu.get(enemy.id, enemy.cpu)) - int(enemy.cpu)
                if loss > 0 and player.can_see_enemy(enemy, game.game_map):
                    self._hits.append(Hit(f"-{loss}", Colors.PURE_WHITE, enemy.x, enemy.y, now))
        else:
            self._hits.clear()
            self._flash_start = float("-inf")
        self._run, self._player_cpu, self._enemy_cpu = run, player.cpu, enemy_cpu

    def active(self, now: float) -> list[Hit]:
        """The numbers still showing, with their progress; drops the rest."""
        self._hits = [h for h in self._hits if now - h.start < NUMBER_SECONDS]
        for hit in self._hits:
            hit.progress = max(0.0, (now - hit.start) / NUMBER_SECONDS)
        return list(self._hits)

    def player_flash(self, now: float) -> float:
        """Strength of the flash, from 1 at the hit down to 0."""
        return max(0.0, min(1.0, 1 - (now - self._flash_start) / FLASH_SECONDS))
