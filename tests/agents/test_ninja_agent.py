#!/usr/bin/env python3
"""
Ninja Agent - pacifist stealth run to the gateway.

The agent explores until it sees the gateway, then walks to it. It never attacks:
enemy tiles are impassable, and tiles inside any enemy's vision cost extra, so the
path prefers shadows. This checks that a pure stealth route to the gateway exists
and that walking it does not force a fight.
"""

import numpy as np
import pytest
import tcod

from rsp.core.config import GameConfig
from tests.test_agent import GameTestAgent

# Extra path cost for a tile any enemy can see (walls are blocked, floor costs 1)
SEEN_TILE_COST = 20


class NinjaAgent(GameTestAgent):
    """Pacifist agent: explore, find the gateway, reach it without attacking."""

    def __init__(self, seed=None, max_turns=1000):
        super().__init__(seed=seed, level=1)
        self.max_turns = max_turns
        self.turns_taken = 0
        self.explored_tiles = set()
        self.gateway_found_turn = None

    @property
    def gateway(self) -> tuple[int, int]:
        return (self.game_map.gateway.x, self.game_map.gateway.y)

    def enemy_vision(self) -> set:
        """All tiles visible to at least one enemy."""
        visibility = self.engine.visibility_manager
        seen = set()
        for enemy in self.enemies:
            seen.update(visibility._compute_fov_set(enemy.x, enemy.y, enemy.vision_range))
        return seen

    def update_exploration(self):
        visible = self.engine.visibility_manager.get_player_visible_tiles(
            self.player, self.engine.turn
        )
        self.explored_tiles.update(visible)
        if self.gateway_found_turn is None and self.gateway in visible:
            self.gateway_found_turn = self.turns_taken

    def nearest_frontier(self) -> tuple[int, int] | None:
        """Closest explored floor tile that borders an unexplored floor tile."""
        best = None
        best_dist = None
        for x, y in self.explored_tiles:
            if (x, y) in self.game_map.walls:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if not (0 <= nx < GameConfig.MAP_WIDTH and 0 <= ny < GameConfig.MAP_HEIGHT):
                    continue
                if (nx, ny) not in self.explored_tiles and (nx, ny) not in self.game_map.walls:
                    dist = abs(x - self.player.x) + abs(y - self.player.y)
                    if dist > 0 and (best_dist is None or dist < best_dist):
                        best, best_dist = (x, y), dist
                    break
        return best

    def stealth_step(self, target: tuple[int, int]) -> bool:
        """Take one step toward target on a path that avoids enemies and their vision."""
        cost = np.ones((GameConfig.MAP_HEIGHT, GameConfig.MAP_WIDTH), dtype=np.int32)
        for x, y in self.enemy_vision():
            if 0 <= x < GameConfig.MAP_WIDTH and 0 <= y < GameConfig.MAP_HEIGHT:
                cost[y, x] = SEEN_TILE_COST
        for x, y in self.game_map.walls:
            cost[y, x] = 0
        for enemy in self.enemies:
            cost[enemy.y, enemy.x] = 0  # Pacifist: never bump-attack

        graph = tcod.path.SimpleGraph(cost=cost, cardinal=2, diagonal=3)
        pathfinder = tcod.path.Pathfinder(graph)
        # TCOD uses (y, x) and includes the start as path[0]
        pathfinder.add_root((self.player.y, self.player.x))
        path = pathfinder.path_to((target[1], target[0])).tolist()[1:]
        if not path:
            return False
        next_y, next_x = path[0]
        return self.move_player(next_x - self.player.x, next_y - self.player.y)

    def run_pacifist_attempt(self) -> dict:
        """
        Play until the gateway is reached, the player dies, or turns run out.

        Returns:
            Dict with status ("reached", "died" or "timeout") and run stats
        """
        initial_hp = self.player.cpu
        initial_enemies = len(self.enemies)
        status = "timeout"

        while self.turns_taken < self.max_turns:
            self.update_exploration()
            if (self.player.x, self.player.y) == self.gateway:
                status = "reached"
                break

            target = self.gateway if self.gateway_found_turn is not None else None
            if target is None:
                target = self.nearest_frontier() or self.gateway

            if not self.stealth_step(target):
                self.wait(1)
            self.turns_taken += 1

            if self.player.cpu <= 0:
                status = "died"
                break

        return {
            "status": status,
            "turns_taken": self.turns_taken,
            "gateway_found_turn": self.gateway_found_turn,
            "damage_taken": max(0, initial_hp - self.player.cpu),
            "enemies_killed": initial_enemies - len(self.enemies),
            "explored_tiles": len(self.explored_tiles),
        }


class TestNinjaAgent:
    """Pacifist stealth run outcome on a fixed seed."""

    def test_ninja_reaches_gateway_without_fighting(self):
        """Seed 2: explore, spot the gateway, walk onto it unseen, kill nothing.

        The route is deterministic per seed. Many seeds still get the agent caught
        (it does not time patrols), so this pins one map with a clean stealth line.
        Changes to level generation or to the order of random draws can move it.
        """
        agent = NinjaAgent(seed=2, max_turns=300)

        result = agent.run_pacifist_attempt()

        assert result["status"] == "reached", result
        assert result["gateway_found_turn"] is not None
        assert result["gateway_found_turn"] <= result["turns_taken"]
        assert result["enemies_killed"] == 0, "Pacifist run must not kill anything"
        assert result["damage_taken"] == 0, "Stealth route should never be hit"
        assert "GATEWAY" in agent.engine.dialogue_state.get_active().title


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
