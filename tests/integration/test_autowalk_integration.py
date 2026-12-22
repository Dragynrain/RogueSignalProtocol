#!/usr/bin/env python3
"""
Integration tests for auto-walk (click-to-walk) system.

Tests the complete auto-walk flow including:
- TCOD pathfinding integration
- Stop conditions (enemy detection, damage, blocking)
- User cancellation
- Visual path preview
- Mouse click integration
"""

import unittest
from types import SimpleNamespace

from rsp.core.config import GameConfig
from rsp.entities.base import Position
from rsp.entities.characters import Enemy
from rsp.entities.player import Player
from rsp.level.map import GameMap
from rsp.utils.autowalk import AutoWalk


def make_autowalk_env():
    """Open map, player at (10, 10), no enemies.

    AutoWalk only reads game_map, player and enemies from the engine, so a full
    GameEngine (with level generation, about 1 s per test) is not needed.
    """
    game_map = GameMap(GameConfig.MAP_WIDTH, GameConfig.MAP_HEIGHT)
    game_map.walls.clear()
    game_map.invalidate_transparency_cache()
    engine = SimpleNamespace(game_map=game_map, player=Player(10, 10), enemies=[])
    return engine, AutoWalk()


class TestAutoWalkBasic(unittest.TestCase):
    """Test basic auto-walk pathfinding and execution."""

    def setUp(self):
        self.engine, self.autowalk = make_autowalk_env()

    def test_autowalk_straight_path(self):
        """Test auto-walk with straight unobstructed path."""
        start_pos = Position(10, 10)
        target_pos = Position(15, 10)  # 5 tiles east

        # Start auto-walk
        success = self.autowalk.start(start_pos, target_pos, self.engine)

        self.assertTrue(success, "Auto-walk should start successfully")
        self.assertTrue(self.autowalk.is_active(), "Auto-walk should be active")
        # 5 tiles east on an open map: exactly 5 steps (start tile not included)
        self.assertEqual(len(self.autowalk.path), 5)
        # Verify destination is correct
        self.assertEqual(self.autowalk.path[-1], target_pos, "Last position should be target")

    def test_autowalk_diagonal_path(self):
        """Test auto-walk with diagonal movement."""
        start_pos = Position(10, 10)
        target_pos = Position(15, 15)  # Diagonal

        success = self.autowalk.start(start_pos, target_pos, self.engine)

        self.assertTrue(success)
        self.assertTrue(self.autowalk.is_active())
        # Diagonal moves cost 1, so 5 diagonal steps
        self.assertEqual(len(self.autowalk.path), 5)
        self.assertEqual(self.autowalk.path[-1], target_pos)

    def test_autowalk_around_obstacle(self):
        """Test auto-walk pathfinding around walls."""
        start_pos = Position(10, 10)
        target_pos = Position(15, 10)

        # Create wall obstacle between start and target
        for y in range(8, 13):
            self.engine.game_map.walls.add((12, y))
        self.engine.game_map.invalidate_transparency_cache()

        success = self.autowalk.start(start_pos, target_pos, self.engine)

        self.assertTrue(success, "Should find path around obstacle")
        self.assertTrue(self.autowalk.is_active())
        # Path should exist and reach destination
        self.assertGreater(len(self.autowalk.path), 0)
        self.assertEqual(self.autowalk.path[-1], target_pos)

    def test_autowalk_no_path_to_wall(self):
        """Test auto-walk correctly fails when target is a wall."""
        start_pos = Position(10, 10)
        target_pos = Position(15, 10)

        # Make target a wall
        self.engine.game_map.walls.add((15, 10))
        self.engine.game_map.invalidate_transparency_cache()

        success = self.autowalk.start(start_pos, target_pos, self.engine)

        self.assertFalse(success, "Should fail to start auto-walk to wall")
        self.assertFalse(self.autowalk.is_active())

    def test_autowalk_no_path_blocked(self):
        """Test auto-walk fails when completely blocked."""
        start_pos = Position(10, 10)
        target_pos = Position(15, 10)

        # Surround player with walls (completely blocked)
        for x in range(9, 12):
            for y in range(9, 12):
                if not (x == 10 and y == 10):  # Don't block player position
                    self.engine.game_map.walls.add((x, y))
        self.engine.game_map.invalidate_transparency_cache()

        success = self.autowalk.start(start_pos, target_pos, self.engine)

        self.assertFalse(success, "Should fail when no path exists")
        self.assertFalse(self.autowalk.is_active())


class TestAutoWalkStopConditions(unittest.TestCase):
    """Test auto-walk stop conditions (enemy detection, damage, blocking)."""

    def setUp(self):
        self.engine, self.autowalk = make_autowalk_env()

    def test_stop_on_enemy_detection(self):
        """Test auto-walk stops when enemy becomes visible."""
        start_pos = Position(10, 10)
        target_pos = Position(20, 10)

        # Start auto-walk
        self.autowalk.start(start_pos, target_pos, self.engine)
        self.assertTrue(self.autowalk.is_active())

        # Place enemy in vision range (but not initially visible)
        enemy = Enemy(Position(25, 10), "scanner")
        self.engine.enemies.append(enemy)

        # Move player closer so enemy becomes visible
        self.engine.player.position = Position(15, 10)

        # Check stop conditions
        should_stop, reason = self.autowalk.check_stop_conditions(self.engine)

        # Precondition: the enemy is visible, otherwise this test checks nothing
        self.assertTrue(self.engine.player.can_see_enemy(enemy, self.engine.game_map))
        self.assertTrue(should_stop, "Should stop when enemy visible")
        self.assertIn("Enemy", reason, "Reason should mention enemy")

    def test_stop_on_player_damage(self):
        """Test auto-walk stops when player takes damage."""
        start_pos = Position(10, 10)
        target_pos = Position(20, 10)

        # Start auto-walk
        self.autowalk.start(start_pos, target_pos, self.engine)

        # Simulate damage
        self.engine.player.cpu -= 10

        # Check stop conditions
        should_stop, reason = self.autowalk.check_stop_conditions(self.engine)

        self.assertTrue(should_stop, "Should stop when taking damage")
        self.assertIn("damage", reason.lower(), "Reason should mention damage")

    def test_stop_on_path_blocked_by_wall(self):
        """Test auto-walk stops when path becomes blocked by wall."""
        start_pos = Position(10, 10)
        target_pos = Position(20, 10)

        # Start auto-walk
        self.autowalk.start(start_pos, target_pos, self.engine)

        # Simulate path becoming blocked (e.g., door closes)
        # Block the next tile in the path
        self.assertGreater(len(self.autowalk.path), 0)
        next_tile = self.autowalk.path[0]
        self.engine.game_map.walls.add((next_tile.x, next_tile.y))
        self.engine.game_map.invalidate_transparency_cache()

        should_stop, reason = self.autowalk.check_stop_conditions(self.engine)

        self.assertTrue(should_stop, "Should stop when path blocked")
        self.assertIn("blocked", reason.lower(), "Reason should mention blocking")

    def test_stop_on_destination_reached(self):
        """Test auto-walk stops when destination reached."""
        start_pos = Position(10, 10)
        target_pos = Position(12, 10)  # Only 2 steps away

        # Start auto-walk
        self.autowalk.start(start_pos, target_pos, self.engine)

        # Simulate reaching destination by exhausting path
        self.autowalk.current_step = len(self.autowalk.path)

        # Check stop conditions
        should_stop, reason = self.autowalk.check_stop_conditions(self.engine)

        self.assertTrue(should_stop, "Should stop when destination reached")
        self.assertIn("reached", reason.lower(), "Reason should mention destination")


class TestAutoWalkExecution(unittest.TestCase):
    """Test auto-walk step-by-step execution."""

    def setUp(self):
        self.engine, self.autowalk = make_autowalk_env()

    def test_get_next_move_returns_adjacent(self):
        """Test get_next_move returns adjacent movement delta."""
        start_pos = Position(10, 10)
        target_pos = Position(15, 10)

        self.autowalk.start(start_pos, target_pos, self.engine)

        next_move = self.autowalk.get_next_move(self.engine)

        self.assertIsNotNone(next_move, "Should return next move")
        dx, dy = next_move
        # Move should be adjacent (max 1 in any direction)
        self.assertLessEqual(abs(dx), 1, "dx should be -1, 0, or 1")
        self.assertLessEqual(abs(dy), 1, "dy should be -1, 0, or 1")


class TestAutoWalkPathPreview(unittest.TestCase):
    """Test path preview functionality for rendering."""

    def setUp(self):
        self.engine, self.autowalk = make_autowalk_env()

    def test_get_remaining_path(self):
        """Test get_remaining_path returns correct positions."""
        start_pos = Position(10, 10)
        target_pos = Position(15, 10)

        self.autowalk.start(start_pos, target_pos, self.engine)

        remaining = self.autowalk.get_remaining_path()

        self.assertGreater(len(remaining), 0, "Should have remaining path")
        self.assertEqual(len(remaining), len(self.autowalk.path))
        # Last position should be the target
        self.assertEqual(remaining[-1].x, target_pos.x)
        self.assertEqual(remaining[-1].y, target_pos.y)

    def test_get_remaining_path_decreases_as_walking(self):
        """Test remaining path decreases as we advance steps."""
        start_pos = Position(10, 10)
        target_pos = Position(15, 10)

        self.autowalk.start(start_pos, target_pos, self.engine)
        initial_remaining = len(self.autowalk.get_remaining_path())

        self.autowalk.advance_step()
        after_step = len(self.autowalk.get_remaining_path())

        self.assertEqual(after_step, initial_remaining - 1)


class TestAutoWalkTCODIntegration(unittest.TestCase):
    """Test TCOD pathfinding integration specifically."""

    def setUp(self):
        self.engine, self.autowalk = make_autowalk_env()

    def test_tcod_pathfinding_uses_walkability_map(self):
        """Test auto-walk respects walkability map (walls are impassable)."""
        start_pos = Position(10, 10)
        target_pos = Position(15, 10)

        # Create L-shaped obstacle forcing path to go around
        for x in range(11, 15):
            self.engine.game_map.walls.add((x, 10))
        for y in range(10, 13):
            self.engine.game_map.walls.add((14, y))
        self.engine.game_map.invalidate_transparency_cache()

        success = self.autowalk.start(start_pos, target_pos, self.engine)

        # Should find path going around the obstacle
        self.assertTrue(success, "Should find path around L-shaped obstacle")

        # Verify path doesn't go through walls
        for pos in self.autowalk.path:
            self.assertFalse(
                self.engine.game_map.is_wall(pos), f"Path should not go through wall at {pos}"
            )

    def test_tcod_pathfinding_handles_complex_maze(self):
        """Test TCOD can navigate complex mazes."""
        start_pos = Position(5, 5)
        target_pos = Position(15, 15)

        # Create a maze-like structure with corridors
        # Vertical walls with gaps
        for y in range(3, 18):
            if y not in [7, 13]:  # Leave gaps
                self.engine.game_map.walls.add((10, y))
        self.engine.game_map.invalidate_transparency_cache()

        success = self.autowalk.start(start_pos, target_pos, self.engine)

        self.assertTrue(success, "Should find path through maze")
        # Path should navigate through the gaps
        self.assertGreater(len(self.autowalk.path), 0)


class TestAutoWalkInterruption(unittest.TestCase):
    """Test auto-walk interruption by various game actions."""

    def setUp(self):
        self.engine, self.autowalk = make_autowalk_env()

    def test_autowalk_cancel_persists_reason(self):
        """Test that cancel() stores the reason for debugging."""
        start_pos = Position(10, 10)
        target_pos = Position(20, 10)

        self.autowalk.start(start_pos, target_pos, self.engine)
        self.assertTrue(self.autowalk.is_active())

        # Cancel with custom reason
        self.autowalk.cancel()

        self.assertFalse(self.autowalk.is_active())
        self.assertIsNotNone(self.autowalk.stop_reason)
        self.assertIn("user", self.autowalk.stop_reason.lower())

    def test_autowalk_cancels_on_path_blocked_mid_walk(self):
        """Test auto-walk stops when path becomes blocked during execution."""
        start_pos = Position(10, 10)
        target_pos = Position(15, 10)

        # Start auto-walk
        self.autowalk.start(start_pos, target_pos, self.engine)
        self.assertTrue(self.autowalk.is_active())

        # Take one step
        next_move = self.autowalk.get_next_move(self.engine)
        self.assertIsNotNone(next_move)
        self.autowalk.advance_step()

        # Now block the next position in the path
        self.assertLess(self.autowalk.current_step, len(self.autowalk.path))
        next_tile = self.autowalk.path[self.autowalk.current_step]
        self.engine.game_map.walls.add((next_tile.x, next_tile.y))
        self.engine.game_map.invalidate_transparency_cache()

        should_stop, reason = self.autowalk.check_stop_conditions(self.engine)

        self.assertTrue(should_stop, "Should stop when path blocked mid-walk")
        self.assertIn("blocked", reason.lower(), "Reason should mention blocking")

    def test_autowalk_cancels_on_enemy_appears_mid_walk(self):
        """Test auto-walk stops when enemy appears during walk."""
        start_pos = Position(10, 10)
        target_pos = Position(20, 10)

        # Start auto-walk
        self.autowalk.start(start_pos, target_pos, self.engine)
        self.assertTrue(self.autowalk.is_active())

        # Take a few steps
        for _ in range(3):
            next_move = self.autowalk.get_next_move(self.engine)
            if next_move:
                dx, dy = next_move
                self.engine.player.position = Position(
                    self.engine.player.x + dx, self.engine.player.y + dy
                )
                self.autowalk.advance_step()

        # Enemy suddenly appears in player's vision
        enemy = Enemy(Position(self.engine.player.x + 5, self.engine.player.y), "scanner")
        self.engine.enemies.append(enemy)

        # Check stop conditions
        should_stop, reason = self.autowalk.check_stop_conditions(self.engine)

        self.assertTrue(self.engine.player.can_see_enemy(enemy, self.engine.game_map))
        self.assertTrue(should_stop, "Should stop when enemy appears mid-walk")
        self.assertIn("enemy", reason.lower(), "Reason should mention enemy")


if __name__ == "__main__":
    unittest.main()
