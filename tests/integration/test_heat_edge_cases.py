"""
Heat Management Edge Case Tests

Tests edge cases and specific behaviors of the heat system:
- Heat at maximum + exploit usage (can player act at max heat?)
- Cooling node timing (immediate vs next turn)
- Overheat damage and heat reset mechanics
- Heat decay rate accuracy (normal vs boosted)
- Speed boost + heat interaction

"""

import pytest

from rsp.core.config import GameBalance
from rsp.entities.base import Position
from rsp.level.map import RestoreNode
from tests.fixtures.simple_fixtures import create_real_enemy


class TestHeatAtMaximum:
    """Test behavior when heat is at or near maximum."""

    def test_exploit_usable_at_max_heat(self, basic_game_engine):
        """Test player can still use exploits at maximum heat."""
        engine = basic_game_engine

        # Set heat to maximum
        engine.player.heat = engine.player.max_heat
        engine.player.inventory_manager.equipped_exploits.append("code_injection")

        # Create target enemy
        bot = create_real_enemy("bot", Position(11, 10))
        engine.player.position = Position(10, 10)
        engine.enemies = [bot]

        # Try to use exploit at max heat
        result = engine.exploit_system.use_exploit("code_injection")

        # Should still work (heat caps, doesn't prevent action)
        assert result is True, "Exploit should be usable at max heat"


class TestCoolingNodeTiming:
    """Test cooling node application timing."""

    def test_cooling_node_applies_each_turn(self, basic_game_engine):
        """Test cooling node reduces heat each turn while standing on it."""
        engine = basic_game_engine

        # Set up cooling node
        cooling_pos = Position(20, 20)
        engine.game_map.cooling_nodes[(cooling_pos.x, cooling_pos.y)] = RestoreNode(
            node_type="cooling"
        )
        engine.player.position = cooling_pos
        engine.player.heat = 80

        expected_drop = GameBalance.COOLING_NODE_EFFECT + GameBalance.HEAT_REDUCTION_NORMAL

        # Stand still for multiple turns: every turn applies the node again
        for _ in range(3):
            before = engine.player.heat
            engine.process_turn()
            assert engine.player.heat == before - expected_drop

    def test_cooling_node_stacks_with_passive_decay(self, basic_game_engine):
        """Test cooling node effect stacks with passive heat decay."""
        engine = basic_game_engine

        # Set up cooling node
        cooling_pos = Position(20, 20)
        engine.game_map.cooling_nodes[(cooling_pos.x, cooling_pos.y)] = RestoreNode(
            node_type="cooling"
        )
        engine.player.position = cooling_pos
        engine.player.heat = 60

        initial_heat = engine.player.heat

        # Process one turn
        engine.process_turn()

        # Cooling node effect plus normal passive decay, both from config
        expected_reduction = GameBalance.COOLING_NODE_EFFECT + GameBalance.HEAT_REDUCTION_NORMAL
        assert initial_heat - engine.player.heat == expected_reduction


class TestHeatDecayRates:
    """Test heat decay rate accuracy."""

    def test_normal_heat_decay_rate(self, basic_game_engine):
        """Test heat decays at normal rate (2 per turn)."""
        engine = basic_game_engine

        # Remove all enemies to prevent combat
        engine.enemies.clear()

        # Set initial heat
        engine.player.heat = 50
        engine.player.temporary_effects["exploit_efficiency_turns"] = 0  # Ensure normal rate

        # Process several turns
        heat_before = engine.player.heat
        turns = 5
        for _ in range(turns):
            engine.process_turn()

        # Calculate expected reduction
        expected_reduction = GameBalance.HEAT_REDUCTION_NORMAL * turns
        actual_reduction = heat_before - engine.player.heat

        # Allow small tolerance
        assert (
            abs(actual_reduction - expected_reduction) <= 1
        ), f"Heat should decay by {expected_reduction} over {turns} turns, got {actual_reduction}"

    def test_boosted_heat_decay_with_exploit_efficiency(self, basic_game_engine):
        """Test heat decays faster with exploit efficiency active."""
        engine = basic_game_engine

        # Remove all enemies
        engine.enemies.clear()

        # Set initial heat and activate exploit efficiency
        engine.player.heat = 50
        engine.player.temporary_effects["exploit_efficiency_turns"] = 10  # Active

        # Process several turns
        heat_before = engine.player.heat
        turns = 3
        for _ in range(turns):
            engine.process_turn()

        # Calculate expected reduction (boosted rate)
        expected_reduction = GameBalance.HEAT_REDUCTION_BOOSTED * turns
        actual_reduction = heat_before - engine.player.heat

        # Allow small tolerance
        assert (
            abs(actual_reduction - expected_reduction) <= 1
        ), f"With exploit efficiency, heat should decay by {expected_reduction} over {turns} turns, got {actual_reduction}"

    def test_heat_doesnt_decay_below_zero(self, basic_game_engine):
        """Test heat stops at zero and doesn't go negative."""
        engine = basic_game_engine

        # Set very low heat
        engine.player.heat = 3

        # Process many turns
        for _ in range(10):
            engine.process_turn()

        # Heat should be 0, not negative
        assert engine.player.heat == 0, f"Heat should not go below 0, got {engine.player.heat}"


class TestSpeedBoostHeatInteraction:
    """Test heat generation with speed boost multiple moves."""

    def test_speed_boost_allows_multiple_moves_per_turn(self, basic_game_engine):
        """Test speed boost grants 2 moves per enemy turn."""
        engine = basic_game_engine

        # Activate speed boost
        engine.player.temporary_effects["speed_boost_turns"] = 5
        engine.player.speed_moves_remaining = 0

        # Process turn (should grant 2 moves)
        engine.process_turn()

        # Should have 2 moves available
        assert (
            engine.player.speed_moves_remaining == 2
        ), f"Speed boost should grant 2 moves, got {engine.player.speed_moves_remaining}"

    def test_heat_decay_applies_per_turn_not_per_move(self, basic_game_engine):
        """Test heat decay happens once per turn, not per speed boost move."""
        engine = basic_game_engine

        # Remove enemies
        engine.enemies.clear()

        # Set heat and activate speed boost
        engine.player.heat = 50
        engine.player.temporary_effects["speed_boost_turns"] = 5
        engine.player.speed_moves_remaining = 2  # Simulate having 2 moves

        initial_heat = engine.player.heat

        # Process one turn (even with 2 moves available)
        engine.process_turn()

        # Heat should decay once, not twice
        expected_reduction = GameBalance.HEAT_REDUCTION_NORMAL
        actual_reduction = initial_heat - engine.player.heat

        assert (
            abs(actual_reduction - expected_reduction) <= 1
        ), f"Heat should decay once per turn, not per move. Expected {expected_reduction}, got {actual_reduction}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
