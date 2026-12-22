"""
Item placement checks on generated levels.

Reads every item dictionary on GameMap (code hacks, exploit pickups, permanent
upgrades, story fragments) and checks that each item sits on a floor tile, inside
the map, on its own tile, and can be reached from the player spawn.
"""

import numpy as np
import pytest
import tcod

from rsp.core.config import GameConfig
from tests.test_agent import GameTestAgent

SEEDS = [77005, 77011]


class ItemCollectorAgent(GameTestAgent):
    """Agent that lists every item on the level."""

    def find_all_items(self) -> list[dict]:
        items = []
        for item_type, items_by_pos in (
            ("code_hack", self.game_map.code_hacks),
            ("exploit", self.game_map.exploit_pickups),
            ("upgrade", self.game_map.permanent_upgrades),
            ("story", self.game_map.story_fragments),
        ):
            items.extend({"pos": pos, "type": item_type} for pos in items_by_pos)
        return items

    def reachable_tiles(self) -> np.ndarray:
        """Distance map from the player over floor tiles (walls blocked)."""
        cost = np.ones((GameConfig.MAP_HEIGHT, GameConfig.MAP_WIDTH), dtype=np.int32)
        for x, y in self.game_map.walls:
            cost[y, x] = 0
        dist = tcod.path.maxarray(cost.shape, dtype=np.int32)
        dist[self.player.y, self.player.x] = 0
        tcod.path.dijkstra2d(dist, cost, cardinal=2, diagonal=3, out=dist)
        return dist


@pytest.fixture(params=SEEDS)
def agent(request):
    return ItemCollectorAgent(seed=request.param, level=1)


class TestItemPlacement:
    """Item placement invariants on generated level 1 maps."""

    def test_level_has_items(self, agent):
        items = agent.find_all_items()
        assert len(agent.game_map.code_hacks) > 0
        assert len(items) > 0

    def test_items_not_in_walls(self, agent):
        for item in agent.find_all_items():
            assert item["pos"] not in agent.game_map.walls, f"{item} is inside a wall"

    def test_items_within_map_bounds(self, agent):
        for item in agent.find_all_items():
            x, y = item["pos"]
            assert 0 <= x < agent.game_map.width, f"{item} outside map width"
            assert 0 <= y < agent.game_map.height, f"{item} outside map height"

    def test_no_duplicate_item_positions(self, agent):
        positions = [item["pos"] for item in agent.find_all_items()]
        assert len(positions) == len(set(positions)), "Multiple items on one tile"

    def test_items_spread_across_map(self, agent):
        positions = [item["pos"] for item in agent.find_all_items()]
        assert len(positions) >= 3
        xs = [x for x, _ in positions]
        ys = [y for _, y in positions]
        assert max(xs) - min(xs) > 2 or max(ys) - min(ys) > 2, "Items clustered in a tiny area"

    def test_every_item_reachable_from_spawn(self, agent):
        dist = agent.reachable_tiles()
        unreachable_value = np.iinfo(np.int32).max
        for item in agent.find_all_items():
            x, y = item["pos"]
            assert dist[y, x] != unreachable_value, f"{item} cannot be reached from spawn"

    def test_collect_item_by_walking_to_it(self, agent):
        """Walking onto a code hack picks it up."""
        dist = agent.reachable_tiles()
        target = min(agent.game_map.code_hacks, key=lambda pos: dist[pos[1], pos[0]])
        agent.engine.enemies.clear()

        assert agent.move_to(*target, max_steps=300)
        assert target not in agent.game_map.code_hacks, "Code hack should be picked up"
