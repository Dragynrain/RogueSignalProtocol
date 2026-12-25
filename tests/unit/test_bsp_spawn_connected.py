"""
BSP level generation (used by tests, not by the game's default generator):
the same seed gives the same map, and the player's spawn tile is always joined
to the rooms. The split used tcod's unseeded RNG, and nothing joined the spawn
tile, so about 1 seed in 75 left the player sealed in a pocket of some 30 tiles
with the rest of the level walled off (the source of a flaky smoke test).
"""

import pytest

from rsp.core.config import GameConfig
from rsp.level.generator import LevelGenerator
from rsp.level.map import GameMap
from rsp.systems.ascension import AscensionModifiers


def _generate(seed):
    game_map = GameMap(GameConfig.MAP_WIDTH, GameConfig.MAP_HEIGHT)
    generator = LevelGenerator(game_map, use_bsp=True)
    generator.generate_level(1, seed, AscensionModifiers())
    return game_map, generator


def test_same_seed_same_map():
    first, _ = _generate(203)
    second, _ = _generate(203)
    assert first.walls == second.walls


@pytest.mark.parametrize("seed", [50, 159, 203, 285, 1, 2])
def test_spawn_reaches_the_level(seed):
    game_map, generator = _generate(seed)
    floor = GameConfig.MAP_WIDTH * GameConfig.MAP_HEIGHT - len(game_map.walls)
    assert generator.corridor_tiles
    assert floor > 300, f"only {floor} floor tiles left after sealing"
