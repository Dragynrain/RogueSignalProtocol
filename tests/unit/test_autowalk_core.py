#!/usr/bin/env python3
"""
Unit tests for auto-walk core functionality.

Tests the AutoWalk class methods and state management without
complex game engine setup.
"""

import unittest

from rsp.entities.base import Position
from rsp.utils.autowalk import AutoWalk


class TestAutoWalkState(unittest.TestCase):
    """Test auto-walk state management."""

    def setUp(self):
        """Set up test fixtures."""
        self.autowalk = AutoWalk()

    def test_initial_state_inactive(self):
        """Test auto-walk starts inactive."""
        self.assertFalse(self.autowalk.is_active())
        self.assertEqual(len(self.autowalk.path), 0)
        self.assertEqual(self.autowalk.current_step, 0)

    def test_stop_sets_inactive(self):
        """Test stop() deactivates auto-walk."""
        # Manually set active for testing
        self.autowalk.active = True
        self.autowalk.path = [Position(1, 1), Position(2, 2)]

        self.autowalk.stop("Test stop")

        self.assertFalse(self.autowalk.is_active())
        self.assertEqual(len(self.autowalk.path), 0)
        self.assertEqual(self.autowalk.current_step, 0)
        self.assertEqual(self.autowalk.stop_reason, "Test stop")

    def test_cancel_stops_with_reason(self):
        """Test cancel() stops with user cancellation reason."""
        self.autowalk.active = True

        self.autowalk.cancel()

        self.assertFalse(self.autowalk.is_active())
        self.assertIsNotNone(self.autowalk.stop_reason)
        self.assertIn("cancel", self.autowalk.stop_reason.lower())

    def test_advance_step_increments(self):
        """Test advance_step() increments step counter."""
        self.autowalk.active = True
        self.autowalk.path = [Position(1, 1), Position(2, 2), Position(3, 3)]
        self.autowalk.current_step = 0

        self.autowalk.advance_step()

        self.assertEqual(self.autowalk.current_step, 1)

    def test_get_remaining_path_when_inactive(self):
        """Test get_remaining_path returns empty list when inactive."""
        result = self.autowalk.get_remaining_path()

        self.assertEqual(len(result), 0)

    def test_get_remaining_path_returns_subset(self):
        """Test get_remaining_path returns remaining positions."""
        self.autowalk.active = True
        self.autowalk.path = [Position(1, 1), Position(2, 2), Position(3, 3)]
        self.autowalk.current_step = 1

        remaining = self.autowalk.get_remaining_path()

        self.assertEqual(len(remaining), 2)
        self.assertEqual(remaining[0], Position(2, 2))
        self.assertEqual(remaining[1], Position(3, 3))


class TestAutoWalkStepGuards(unittest.TestCase):
    """Branches of get_next_move / check_stop_conditions that guard bad paths."""

    def setUp(self):
        from types import SimpleNamespace

        from rsp.core.config import GameConfig
        from rsp.entities.player import Player
        from rsp.level.map import GameMap

        game_map = GameMap(GameConfig.MAP_WIDTH, GameConfig.MAP_HEIGHT)
        game_map.walls.clear()
        game_map.invalidate_transparency_cache()
        self.engine = SimpleNamespace(game_map=game_map, player=Player(10, 10), enemies=[])
        self.autowalk = AutoWalk()

    def test_get_next_move_at_end_of_path_stops_with_destination_reached(self):
        self.assertTrue(self.autowalk.start(Position(10, 10), Position(12, 10), self.engine))
        self.autowalk.current_step = len(self.autowalk.path)

        self.assertIsNone(self.autowalk.get_next_move(self.engine))
        self.assertFalse(self.autowalk.is_active())
        self.assertEqual(self.autowalk.stop_reason, "Destination reached")

    def test_non_adjacent_next_step_stops_with_path_error(self):
        self.assertTrue(self.autowalk.start(Position(10, 10), Position(15, 10), self.engine))
        self.engine.player.position = Position(30, 30)  # player displaced off the path

        self.assertIsNone(self.autowalk.get_next_move(self.engine))
        self.assertFalse(self.autowalk.is_active())
        self.assertIn("non-adjacent", self.autowalk.stop_reason)

    def test_enemy_on_next_tile_blocks_path(self):
        from rsp.entities.characters import Enemy

        self.assertTrue(self.autowalk.start(Position(10, 10), Position(15, 10), self.engine))
        enemy = Enemy(self.autowalk.path[0], "scanner")
        # Keep the enemy out of sight so the visibility check does not fire first
        self.engine.player.can_see_enemy = lambda e, m: False
        self.engine.enemies.append(enemy)

        should_stop, reason = self.autowalk.check_stop_conditions(self.engine)

        self.assertTrue(should_stop)
        self.assertEqual(reason, "Path blocked by enemy")


if __name__ == "__main__":
    unittest.main()
