#!/usr/bin/env python3
"""
Smoke Tests for Game Integration

Basic integration tests to verify core gameplay systems work together.
These tests run the actual game engine in headless mode to catch
integration bugs that unit tests might miss.
"""

import os
import sys

import pytest

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from rsp.entities.base import Position
from tests.test_agent import GameTestAgent


class TestMovement:
    """Test player movement mechanics."""

    def test_player_can_move_in_all_directions(self):
        """Player moves exactly one tile in each of the 8 directions."""
        agent = GameTestAgent(seed=42)
        agent.engine.enemy_manager.enemies.clear()
        cx, cy = agent.player.x, agent.player.y
        # Open the 3x3 block around the start so every direction is walkable
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                agent.game_map.walls.discard((cx + dx, cy + dy))

        directions = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)]
        for dx, dy in directions:
            agent.player.position = Position(cx, cy)
            assert agent.move_player(dx, dy), f"move ({dx}, {dy}) was blocked"
            assert (agent.player.x, agent.player.y) == (cx + dx, cy + dy), f"move ({dx}, {dy})"

        agent.assert_alive()

    def test_player_movement_updates_position(self, agent_with_walkable_adjacent):
        """Moving player should update position coordinates."""
        agent = agent_with_walkable_adjacent
        initial_x = agent.player.x
        initial_y = agent.player.y

        # Find a walkable direction (guaranteed to exist by fixture)
        for dx, dy in [(1, 0), (0, 1), (-1, 0), (0, -1)]:
            new_x = initial_x + dx
            new_y = initial_y + dy

            # Check bounds
            if 0 <= new_x < 80 and 0 <= new_y < 50:
                # Check if walkable (not a wall)
                if (new_x, new_y) not in agent.game_map.walls:
                    success = agent.move_player(dx, dy)
                    if success:
                        assert agent.player.x == new_x, f"Expected x={new_x}, got {agent.player.x}"
                        assert agent.player.y == new_y, f"Expected y={new_y}, got {agent.player.y}"
                        return  # Test passed

        # Fixture guarantees walkable adjacent - this should never be reached
        raise AssertionError("Fixture failed to provide walkable adjacent tile")

    def test_movement_blocked_by_walls(self):
        """Player moves into an open tile but not into a wall."""
        agent = GameTestAgent(seed=42)
        agent.engine.enemy_manager.enemies.clear()
        x, y = agent.player.x, agent.player.y

        # Open tile to the east: the move must succeed
        agent.game_map.walls.discard((x + 1, y))
        assert agent.move_player(1, 0)
        assert (agent.player.x, agent.player.y) == (x + 1, y)

        # Wall to the east of the new position: the move must be refused
        agent.game_map.walls.add((x + 2, y))
        assert not agent.move_player(1, 0)
        assert (agent.player.x, agent.player.y) == (x + 1, y), "Player moved through a wall!"


class TestCombat:
    """Test combat mechanics."""

    def test_bump_attack_damages_enemy(self):
        """Bumping into an enemy should deal damage."""
        agent = GameTestAgent(seed=42)

        # Spawn an enemy next to player
        enemy_x = agent.player.x + 1
        enemy_y = agent.player.y
        enemy = agent.spawn_enemy("bot", enemy_x, enemy_y)
        initial_hp = enemy.cpu

        # Move into enemy (bump attack)
        agent.move_player(1, 0)

        # Enemy should have taken damage or be dead
        if enemy in agent.enemies:
            assert enemy.cpu < initial_hp, "Enemy took no damage from bump attack"
        # else enemy was killed, which is also valid

    def test_killing_enemy_removes_it(self):
        """Killing an enemy should remove it from the game."""
        agent = GameTestAgent(seed=42)

        # Spawn a weak enemy next to player
        enemy_x = agent.player.x + 1
        enemy_y = agent.player.y
        enemy = agent.spawn_enemy("bot", enemy_x, enemy_y)
        enemy.cpu = 1  # Make it very weak

        initial_enemy_count = len(agent.enemies)

        # Attack the enemy (should kill it)
        agent.move_player(1, 0)

        # Enemy count should decrease
        assert len(agent.enemies) < initial_enemy_count, "Dead enemy was not removed"
        assert enemy not in agent.enemies, "Dead enemy still in enemies list"


class TestFieldOfView:
    """Test FOV and visibility mechanics."""

    def test_fov_updates_on_movement(self, agent_with_walkable_adjacent):
        """Field of view follows the player when they move.

        Inside a small room one step can leave the visible set unchanged, so
        walk up to 15 steps and require the set to change at some point.
        """
        agent = agent_with_walkable_adjacent
        agent.engine.enemy_manager.enemies.clear()
        initial_visible = set(agent.engine.visible_tiles)

        changed = False
        for _ in range(15):
            for dx, dy in [(1, 0), (0, 1), (1, 1), (-1, 0), (0, -1)]:
                if agent.move_player(dx, dy):
                    break
            else:
                pytest.fail("player could not move")
            visible = set(agent.engine.visible_tiles)
            assert (agent.player.x, agent.player.y) in visible
            if visible != initial_visible:
                changed = True
                break
        assert changed, "FOV never changed while walking 15 steps"

    def test_player_position_always_visible(self):
        """Player's current position should always be visible."""
        agent = GameTestAgent(seed=42)

        player_pos = (agent.player.x, agent.player.y)
        assert agent.is_visible(
            agent.player.x, agent.player.y
        ), f"Player position {player_pos} is not visible"

    def test_explored_tiles_persist(self):
        """Explored tiles grow as the player moves and are never forgotten."""
        agent = GameTestAgent(seed=42)
        agent.engine.enemy_manager.enemies.clear()
        initial_explored = set(agent.game_map.explored_tiles)

        moves = 0
        for _ in range(5):
            for dx, dy in [(1, 0), (0, 1), (-1, 0), (0, -1)]:
                if agent.move_player(dx, dy):
                    moves += 1
                    break
        assert moves > 0, "player could not move at all"

        final_explored = set(agent.game_map.explored_tiles)
        assert initial_explored <= final_explored, "previously explored tiles were forgotten"
        assert (agent.player.x, agent.player.y) in final_explored
        assert len(final_explored) > len(initial_explored), "moving explored nothing new"


class TestGameState:
    """Test overall game state management."""

    def test_turn_counter_increments(self):
        """Turn counter should increment when turns are processed."""
        agent = GameTestAgent(seed=42)
        initial_turn = agent.turn

        agent.wait(1)

        assert agent.turn > initial_turn, "Turn counter did not increment"

    def test_multiple_turns_execute_without_crash(self):
        """Running multiple turns should not crash."""
        agent = GameTestAgent(seed=42)

        # Run 10 turns
        for _ in range(10):
            agent.wait(1)
            agent.assert_alive()  # Player should still be alive

        # Should have advanced 10 turns
        assert agent.turn >= 10, f"Expected turn >= 10, got {agent.turn}"

    def test_state_snapshot_returns_valid_data(self):
        """get_state() should return valid game state."""
        agent = GameTestAgent(seed=42)
        state = agent.get_state()

        # Validate state structure
        assert "player_hp" in state
        assert "player_pos" in state
        assert "enemies" in state
        assert "turn" in state
        assert "level" in state

        # Validate data types
        assert isinstance(state["player_hp"], int)
        assert isinstance(state["player_pos"], tuple)
        assert isinstance(state["enemies"], list)
        assert isinstance(state["turn"], int)


class TestEnemyBehavior:
    """Test enemy AI and behavior."""

    def test_get_enemy_at_position(self, agent_with_guaranteed_enemy):
        """get_enemy_at should find enemies at their positions."""
        agent, enemy = agent_with_guaranteed_enemy

        # Fixture guarantees at least one enemy
        assert len(agent.enemies) > 0, "Fixture failed to provide enemy"

        found = agent.get_enemy_at(enemy.x, enemy.y)

        assert found is not None, f"Could not find enemy at ({enemy.x}, {enemy.y})"
        assert found == enemy, "Found wrong enemy at position"


if __name__ == "__main__":
    # Allow running tests directly
    pytest.main([__file__, "-v"])
