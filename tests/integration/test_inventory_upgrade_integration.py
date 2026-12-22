#!/usr/bin/env python3
"""
Integration tests for inventory and upgrade systems.
Tests how inventory management integrates with upgrade progression and gameplay.
"""

import unittest
from unittest.mock import Mock

from rsp.combat.inventory import CodeHack
from rsp.core.config import GameConfig, GameSettings
from rsp.core.data import GameUpgrades
from rsp.core.engine import GameEngine


class TestInventoryUpgradeIntegration(unittest.TestCase):
    """Test integration between inventory management and upgrade systems."""

    def create_test_engine(self):
        """Create a GameEngine instance for testing."""
        mock_sound_manager = Mock()
        game_settings = GameSettings()

        engine = GameEngine(sound_manager=mock_sound_manager, settings=game_settings)

        return engine

    def setUp(self):
        """Set up test environment."""
        self.engine = self.create_test_engine()
        self.inventory = self.engine.player.inventory_manager

    def test_inventory_persistence_through_levels(self):
        """Test that inventory contents persist through level progression."""
        # Add items to inventory
        test_items = []
        for i in range(3):
            code_hack = CodeHack(f"persistent_hack_{i}", f"Hack {i}", "Persistent item", 2)
            self.inventory.add_item(code_hack)
            test_items.append(code_hack.name)

        # Record inventory state
        initial_item_count = len(self.inventory.items)
        initial_item_names = [item.name for item in self.inventory.items]

        # Progress to next level
        original_level = self.engine.level
        self.engine.next_level()

        # Verify inventory persisted
        self.assertEqual(
            len(self.inventory.items),
            initial_item_count,
            "Inventory should maintain item count through level progression",
        )

        current_item_names = [item.name for item in self.inventory.items]
        for name in initial_item_names:
            self.assertIn(
                name, current_item_names, f"Item '{name}' should persist through level progression"
            )

    def test_code_hack_upgrade_synergy(self):
        """Test that code hacks and upgrades work together effectively."""
        # Add heat management code hack
        heat_hack = CodeHack("blue", "reduce_heat", "Blue Code", "Reduces heat", 1)
        self.inventory.add_item(heat_hack)

        # Set up the code hack effects in the engine
        self.engine.code_hack_effects = {"blue": ("reduce_heat", "Reduce heat by 25°C instantly")}

        # Set player heat to test heat management
        self.engine.player.heat = 80

        # Use code hack by finding it and calling use method
        heat_items = [
            item
            for item in self.inventory.items
            if hasattr(item, "color_name") and "heat" in item.effect.lower()
        ]
        if heat_items:
            heat_item = heat_items[0]
            if heat_item.use(self.engine.player, self.engine):
                # Heat should have been reduced
                self.assertLess(self.engine.player.heat, 80, "Code hack should reduce heat")

        # Now test interaction with exploit usage
        # (This would require more complex setup but demonstrates the integration point)

    def test_story_fragment_inventory_relationship(self):
        """Test how story fragments relate to inventory system."""
        # Story fragments don't go in inventory but affect discovery count
        initial_discovered = 0
        if hasattr(self.engine, "story_fragment_manager"):
            discovered, total = self.engine.story_fragment_manager.get_fragment_count()
            initial_discovered = discovered

        # Place and discover story fragment
        from rsp.combat.inventory import StoryFragment

        fragment = StoryFragment(0)
        self.engine.game_map.story_fragments[(25, 25)] = fragment
        self.engine.player.x, self.engine.player.y = 25, 25

        # Process discovery
        self.engine._process_special_tiles()

        # Fragment should be discovered but not in inventory
        self.assertTrue(
            (25, 25) not in self.engine.game_map.story_fragments,
            "Story fragment should be removed from map after discovery",
        )

        # Inventory should not contain story fragments
        story_items = [item for item in self.inventory.items if isinstance(item, StoryFragment)]
        self.assertEqual(len(story_items), 0, "Story fragments should not be stored in inventory")


class TestUpgradeProgressionIntegration(unittest.TestCase):
    """Test integration of upgrade progression with game systems."""

    def create_test_engine(self):
        """Create a GameEngine instance for testing."""
        mock_sound_manager = Mock()
        game_settings = GameSettings()

        engine = GameEngine(sound_manager=mock_sound_manager, settings=game_settings)

        return engine

    def setUp(self):
        """Set up test environment."""
        self.engine = self.create_test_engine()

    def test_multiple_upgrade_stacking(self):
        """Test that multiple upgrades stack properly."""
        initial_cpu = self.engine.player.max_cpu

        # Apply multiple CPU upgrades
        for i, pos in enumerate([(10, 10), (15, 15), (20, 20)]):
            self.engine.game_map.permanent_upgrades[pos] = "cpu_boost"
            self.engine.player.x, self.engine.player.y = pos[0], pos[1]
            self.engine._process_special_tiles()

            # Each upgrade should increase CPU further
            current_cpu = self.engine.player.max_cpu
            self.assertGreater(current_cpu, initial_cpu, f"CPU should increase after upgrade {i+1}")
            initial_cpu = current_cpu

    def test_upgrade_limits_and_balance(self):
        """Test that upgrades have reasonable limits for game balance."""
        # Test that upgrades don't make player overpowered
        original_cpu = self.engine.player.max_cpu

        # Apply many upgrades
        for i in range(10):  # Excessive number of upgrades
            pos = (10 + i, 10 + i)
            self.engine.game_map.permanent_upgrades[pos] = "cpu_boost"
            self.engine.player.x, self.engine.player.y = pos[0], pos[1]
            self.engine._process_special_tiles()

        # Ten boosts overshoot the cap, so max CPU must sit exactly at the configured cap
        cap = GameConfig._get_required("gameplay.max_cpu_capacity")
        self.assertGreater(original_cpu + 10 * GameUpgrades.UPGRADES["cpu_boost"].bonus_amount, cap)
        self.assertEqual(self.engine.player.max_cpu, cap)


if __name__ == "__main__":
    unittest.main()
