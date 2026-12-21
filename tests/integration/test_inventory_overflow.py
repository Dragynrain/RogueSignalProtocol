"""
Inventory Large Capacity and Edge Case Tests

NOTE: The inventory system has NO HARD CAPACITY LIMIT (unlimited items allowed).
This test suite focuses on:
- Pickups landing in an already large inventory
- Code hack stacking with many items
- Adding many / duplicate exploit items
"""

import pytest

from rsp.combat.inventory import CodeHack, ExploitItem
from rsp.core.data import GameData
from tests.fixtures.simple_fixtures import create_real_player


@pytest.fixture
def player_with_inventory():
    """Create player with real inventory manager."""
    player = create_real_player()
    return player


@pytest.fixture
def large_inventory_player():
    """Create player with large inventory (many items to test performance)."""
    player = create_real_player()

    # Add many items to test large inventory handling
    exploit_keys = list(GameData.EXPLOITS.keys())
    large_count = 50  # Large but reasonable number for testing

    for i in range(large_count):
        exploit_key = exploit_keys[i % len(exploit_keys)]
        exploit_def = GameData.EXPLOITS[exploit_key]
        item = ExploitItem(exploit_key, exploit_def)
        player.inventory_manager.add_item(item)

    return player


class TestInventoryLargeCapacity:
    """Pickups still land in an inventory that already holds many items."""

    def _step_on(self, engine, player, pickups, item):
        engine.player = player
        pos = (player.x, player.y)
        pickups[pos] = item
        engine.game_session.turn_manager._process_special_tiles()
        assert pos not in pickups, "pickup should be removed from the map"

    def test_pickup_item_with_large_inventory(self, large_inventory_player, basic_game_engine):
        player = large_inventory_player
        manager = player.inventory_manager
        initial_count = len(manager.items)
        key = next(iter(GameData.EXPLOITS))
        item = ExploitItem(key, GameData.EXPLOITS[key])

        self._step_on(basic_game_engine, player, basic_game_engine.game_map.exploit_pickups, item)

        assert len(manager.items) == initial_count + 1
        assert manager.items[-1] is item

    def test_pickup_code_hack_with_large_inventory(self, large_inventory_player, basic_game_engine):
        player = large_inventory_player
        manager = player.inventory_manager
        first = CodeHack("crimson", "restore_cpu", "Crimson Code", "Restores CPU", quantity=1)
        manager.add_item(first)
        initial_count = len(manager.items)
        second = CodeHack("crimson", "restore_cpu", "Crimson Code", "Restores CPU", quantity=1)

        self._step_on(basic_game_engine, player, basic_game_engine.game_map.code_hacks, second)

        assert len(manager.items) == initial_count, "same color stacks, no new entry"
        assert first.quantity == 2


class TestCodeHackStacking:
    """Test code hack stacking behavior with large inventory."""

    def test_inventory_handles_many_items_without_crash(self, player_with_inventory):
        """Test inventory can handle many items without performance issues."""
        player = player_with_inventory
        manager = player.inventory_manager

        # Add 100 items
        exploit_keys = list(GameData.EXPLOITS.keys())
        for i in range(100):
            exploit_key = exploit_keys[i % len(exploit_keys)]
            exploit_def = GameData.EXPLOITS[exploit_key]
            item = ExploitItem(exploit_key, exploit_def)
            result = manager.add_item(item)

            # Verify add_item returns True (successful)
            assert result, f"Adding item {i} should succeed"

        # Verify all items added
        assert len(manager.items) >= 100, "Should have at least 100 items"


class TestInventoryEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_empty_inventory_to_large_inventory_workflow(self, player_with_inventory):
        """Test filling inventory from empty to large size."""
        player = player_with_inventory
        manager = player.inventory_manager

        # Start with empty inventory
        manager.items = []
        assert len(manager.items) == 0

        # Fill with many items
        target_count = 75
        exploit_keys = list(GameData.EXPLOITS.keys())

        for i in range(target_count):
            exploit_key = exploit_keys[i % len(exploit_keys)]
            exploit_def = GameData.EXPLOITS[exploit_key]
            item = ExploitItem(exploit_key, exploit_def)
            manager.add_item(item)

        # Final count should match target
        assert len(manager.items) == target_count

    def test_adding_duplicate_exploits(self, player_with_inventory):
        """Test adding same exploit multiple times (should create separate items)."""
        player = player_with_inventory
        manager = player.inventory_manager

        # Add same exploit 5 times
        exploit_key = list(GameData.EXPLOITS.keys())[0]
        exploit_def = GameData.EXPLOITS[exploit_key]

        initial_count = len(manager.items)

        for i in range(5):
            item = ExploitItem(exploit_key, exploit_def)
            manager.add_item(item)

        final_count = len(manager.items)

        # Should have 5 separate items (exploits don't stack, only code hacks do)
        assert final_count == initial_count + 5, "Each exploit should be a separate item"
