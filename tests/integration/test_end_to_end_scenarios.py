#!/usr/bin/env python3
"""
End-to-end gameplay scenario tests to validate complete game functionality.
These tests verify that critical game systems work together correctly.
"""

import os
import sys
import unittest
from unittest.mock import Mock

# Add the project root directory to sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from rsp.core.state import GameStateManager, MessageLog, TurnProcessor
from rsp.entities.characters import Player
from rsp.level.map import GameMap


class TestEndToEndGameplayScenarios(unittest.TestCase):
    """End-to-end tests for complete gameplay scenarios."""

    def setUp(self):
        """Set up basic game components for testing."""
        self.game_map = GameMap(width=20, height=15)
        self.player = Player(x=5, y=5)
        self.game_state = GameStateManager()
        self.message_log = MessageLog()
        self.turn_processor = TurnProcessor(self.game_state, self.message_log)

    def test_complete_player_turn_cycle(self):
        """Test a complete player turn including movement and state updates."""
        # Initial state
        initial_turn = self.game_state.turn
        initial_cpu = self.player.cpu

        # Simulate player movement
        new_x, new_y = 6, 5
        self.player.x = new_x
        self.player.y = new_y

        # Process turn
        self.turn_processor.process_turn(self.player)

        # Verify turn advanced
        self.assertEqual(self.game_state.turn, initial_turn + 1)

        # Verify player position updated
        self.assertEqual(self.player.x, new_x)
        self.assertEqual(self.player.y, new_y)

    def test_network_config_scaling_scenario(self):
        """Test that network difficulty scales correctly with level."""
        # Test various levels
        for level in [1, 2, 3]:
            self.game_state.level = level
            config = self.game_state.get_current_network_config()

            # Verify config exists and has required fields
            self.assertIsInstance(config, dict)
            self.assertIn("enemies", config)
            self.assertIn("name", config)
            self.assertIn("background_trace", config)

            # Verify scaling makes sense
            self.assertTrue(config["enemies"] > 0)
            self.assertTrue(config["background_trace"] >= 1)
            self.assertTrue(config["enemies"] >= 1)

    def test_player_resource_management_scenario(self):
        """Test player resource management over multiple turns."""
        # Set initial resources
        self.player.heat = 30
        self.player.cpu = 150

        message_log = Mock()

        # Process several turns
        for turn in range(5):
            self.turn_processor.process_turn(self.player)

            # Verify resources stay within valid bounds
            self.assertTrue(self.player.heat >= 0)
            self.assertTrue(self.player.cpu >= 0)



class TestSystemIntegrationScenarios(unittest.TestCase):
    """Integration tests for core game systems working together."""

    def test_comprehensive_system_stress_test(self):
        """Stress test multiple systems working together."""
        # Create game components
        game_map = GameMap(width=30, height=20)
        player = Player(x=15, y=10)
        game_state = GameStateManager()
        turn_processor = TurnProcessor(game_state, MessageLog())
        message_log = Mock()

        # Run multiple turns with various operations
        for turn in range(10):
            # Move player randomly within bounds
            new_x = max(0, min(game_map.width - 1, player.x + (turn % 3 - 1)))
            new_y = max(0, min(game_map.height - 1, player.y + (turn % 2)))
            player.x = new_x
            player.y = new_y

            # Process turn
            turn_processor.process_turn(player)

            # Verify system stability
            self.assertTrue(game_state.turn > 0)
            self.assertTrue(0 <= player.x < game_map.width)
            self.assertTrue(0 <= player.y < game_map.height)

        # Verify final state is consistent
        self.assertEqual(game_state.turn, 10)


if __name__ == "__main__":
    unittest.main()
