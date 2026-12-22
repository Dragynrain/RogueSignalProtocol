#!/usr/bin/env python3
"""
Exploration Agent - Goal-Oriented Testing

Smart agent that tries to explore the entire map.
Tests pathfinding, FOV, and map generation.
"""

import os
import sys
from collections import deque

import numpy as np
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from rsp.entities.base import Position
from rsp.entities.characters import PathfindingHelper
from tests.test_agent import GameTestAgent


class ExplorationAgent:
    """
    Agent that systematically explores the map.

    This tests:
    - Pathfinding doesn't get stuck
    - Map generation creates reachable areas
    - FOV updates correctly
    - No infinite loops in movement
    """

    def __init__(self, agent: GameTestAgent):
        self.agent = agent
        self.visited_tiles = set()
        self.stuck_count = 0
        self.max_stuck = 10

    def find_nearest_unexplored(self):
        """Find nearest unexplored visible tile."""
        visible = self.agent.engine.visible_tiles
        player_pos = (self.agent.player.x, self.agent.player.y)

        unexplored_visible = [
            tile
            for tile in visible
            if tile not in self.visited_tiles and tile not in self.agent.game_map.walls
        ]

        if not unexplored_visible:
            return None

        # Find closest by Manhattan distance
        def distance(tile):
            return abs(tile[0] - player_pos[0]) + abs(tile[1] - player_pos[1])

        return min(unexplored_visible, key=distance)

    def explore_map(self, max_turns: int = 500):
        """
        Try to explore as much of the map as possible.

        Returns:
            Statistics about exploration
        """
        stats = {
            "turns_taken": 0,
            "tiles_explored": 0,
            "tiles_visible": 0,
            "got_stuck": False,
        }

        last_position = None
        stuck_counter = 0

        for turn in range(max_turns):
            stats["turns_taken"] = turn + 1

            # Stop if player died
            if self.agent.engine.game_over:
                break

            # Mark current position as visited
            current = (self.agent.player.x, self.agent.player.y)
            self.visited_tiles.add(current)

            # Check if stuck in same position
            if current == last_position:
                stuck_counter += 1
                if stuck_counter > self.max_stuck:
                    stats["got_stuck"] = True
                    break
            else:
                stuck_counter = 0

            last_position = current

            # Find unexplored area
            target = self.find_nearest_unexplored()

            if target is None:
                # No more unexplored visible tiles - try to find any unexplored tile
                # This would require more sophisticated pathfinding
                break

            # Use proper TCOD pathfinding to reach target
            target_pos = Position(target[0], target[1])
            player_pos = Position(self.agent.player.x, self.agent.player.y)

            # Create cost map for pathfinding
            walkability = self.agent.game_map.get_walkability_map()
            cost_map = np.where(walkability, 10, 0).astype(np.int32)

            # Calculate path using PathfindingHelper
            path = PathfindingHelper.calculate_simple_path(player_pos, target_pos, cost_map)

            if path is None or len(path) < 2:
                # No path found - wait a turn
                self.agent.wait(1)
                continue

            # Get next step in path (skip current position)
            next_step = path[1]  # path[0] is current position
            next_x, next_y = next_step[1], next_step[0]  # Convert from (y, x) to (x, y)

            # Calculate movement delta
            dx = next_x - self.agent.player.x
            dy = next_y - self.agent.player.y

            # Try to move
            if not self.agent.move_player(dx, dy):
                # Path is blocked (shouldn't happen with proper pathfinding)
                # Wait a turn
                self.agent.wait(1)

        # Calculate stats
        stats["tiles_explored"] = len(self.visited_tiles)
        stats["tiles_visible"] = len(self.agent.engine.visible_tiles)
        return stats


def reachable_from(game_map, start):
    """Walkable tiles connected to start (8-way), from the map's walkability grid."""
    walkable = game_map.get_walkability_map()  # indexed [y, x]
    height, width = walkable.shape
    seen = {start}
    queue = deque([start])
    while queue:
        x, y = queue.popleft()
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                nx, ny = x + dx, y + dy
                if 0 <= nx < width and 0 <= ny < height and (nx, ny) not in seen:
                    if walkable[ny, nx]:
                        seen.add((nx, ny))
                        queue.append((nx, ny))
    return seen


class TestExplorationAgent:
    """Goal-oriented exploration of level 1 with enemies removed.

    Enemies are cleared so the run measures pathfinding, map connectivity and
    FOV exploration. With enemies present the agent walks into them and dies
    after about 100-180 turns, which says nothing about exploration.
    """

    MAX_TURNS = 200

    @pytest.mark.parametrize("seed", [1, 100, 300])
    def test_agent_explores_reachable_map_without_getting_stuck(self, seed):
        agent = GameTestAgent(seed=seed)
        agent.engine.enemy_manager.enemies.clear()
        spawn = (agent.player.x, agent.player.y)
        reachable = reachable_from(agent.game_map, spawn)
        gateway = (agent.game_map.gateway.x, agent.game_map.gateway.y)
        assert gateway in reachable, f"seed {seed}: gateway not reachable from spawn"

        explorer = ExplorationAgent(agent)
        stats = explorer.explore_map(max_turns=self.MAX_TURNS)

        assert not agent.engine.game_over, f"seed {seed}: player died with no enemies"
        assert not stats["got_stuck"], f"seed {seed}: agent stuck at {agent.player.position}"
        assert stats["turns_taken"] == self.MAX_TURNS, f"seed {seed}: ran out of targets early"
        # The agent steps onto a new tile on most turns (about 0.9 per turn measured)
        assert stats["tiles_explored"] >= self.MAX_TURNS * 0.75, stats
        # Every visited tile is a real floor tile connected to spawn
        assert explorer.visited_tiles <= reachable
        # FOV marked a large share of the reachable floor as explored
        explored_floor = reachable & set(agent.game_map.explored_tiles)
        assert len(explored_floor) >= 0.5 * len(
            reachable
        ), f"seed {seed}: explored {len(explored_floor)} of {len(reachable)} reachable tiles"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
