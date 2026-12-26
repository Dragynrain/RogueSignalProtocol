"""
CPU changes as they happen, for hit feedback in graphics mode.

Player and Enemy record every change to their cpu here (their cpu is a
property), with where the entity stood and when. The renderer drains the list
once a frame. Recording each change, instead of comparing CPU between frames,
keeps a killing blow (the enemy is gone by the next frame) and damage healed
in the same frame from being lost.

The list is bounded, so it cannot grow while nothing drains it (glyph mode).
"""

import time
from collections import deque
from dataclasses import dataclass

MAX_CHANGES = 256


@dataclass(frozen=True)
class CpuChange:
    """One change to an entity's CPU."""

    entity: object
    delta: int
    x: int
    y: int
    time: float


_changes: deque[CpuChange] = deque(maxlen=MAX_CHANGES)


def record(entity, delta: int) -> None:
    """Note that entity's CPU changed by delta, where it stands now."""
    _changes.append(CpuChange(entity, int(delta), entity.x, entity.y, time.time()))


def drain() -> list[CpuChange]:
    """Every change since the last drain, oldest first."""
    changes = list(_changes)
    _changes.clear()
    return changes


class TracksCpu:
    """Mixin: a cpu attribute that records its changes. The first assignment
    (in __init__) is not a change."""

    @property
    def cpu(self):
        return self._cpu

    @cpu.setter
    def cpu(self, value):
        old = self.__dict__.get("_cpu")
        self._cpu = value
        if old is not None and int(value) != int(old):
            record(self, int(value) - int(old))
