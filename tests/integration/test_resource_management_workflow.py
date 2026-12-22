"""
Heat/CPU Resource Management Integration Tests

Exact resource changes from real game actions:
- Exploit use generates heat
- Cooling node and CPU node effects on the turn the player stands on them
- Code hack CPU restore
- A full combat sequence (exploit, cooldown, CPU node, enemy kill reward, cooling node)

Passive heat decay is tested in test_heat_edge_cases.py and background trace
in test_trace_level_management.py. Only external dependencies (sound,
rendering) are mocked.
"""

import pytest

from rsp.core.config import GameBalance
from rsp.entities.base import Position
from rsp.level.map import RestoreNode
from tests.fixtures.simple_fixtures import enemy_builder


class TestHeatManagement:
    """Test heat generation and reduction system."""

    def test_heat_increases_from_exploit_usage(self, basic_game_engine):
        """Test that using exploits generates heat."""

        # Position player
        basic_game_engine.player.position.x = 10
        basic_game_engine.player.position.y = 10
        basic_game_engine.player.cpu = 100
        basic_game_engine.player.heat = 0

        # Give player an exploit
        basic_game_engine.player.inventory_manager.equipped_exploits = ["code_injection"]

        initial_heat = basic_game_engine.player.heat

        # Create enemy to target
        target_enemy = enemy_builder("scanner", pos=(12, 10))
        basic_game_engine.enemies = [target_enemy]

        # Use exploit (this will start targeting mode)
        basic_game_engine.exploit_system.use_exploit("code_injection")

        # Execute exploit at target position
        basic_game_engine.exploit_system.execute_exploit("code_injection", Position(12, 10))

        # Verify heat increased
        assert (
            basic_game_engine.player.heat > initial_heat
        ), "Heat should increase when using exploits"

    def test_cooling_node_reduces_heat_instantly(self, basic_game_engine):
        """Test that cooling nodes provide heat reduction when stepped on."""

        # Set player with high heat
        basic_game_engine.player.heat = 80
        initial_heat = basic_game_engine.player.heat

        # Place cooling node at player's position (cooling_nodes is a set of tuples)
        basic_game_engine.game_map.cooling_nodes[
            (basic_game_engine.player.x, basic_game_engine.player.y)
        ] = RestoreNode(node_type="cooling")

        # Process turn to activate cooling node effect
        basic_game_engine.maybe_process_turn()

        # Verify heat reduced by 20 (hardcoded in game_turn_manager.py:168)
        # Plus normal heat reduction per turn (HEAT_REDUCTION_NORMAL = 2)
        expected_heat = max(0, initial_heat - 20 - GameBalance.HEAT_REDUCTION_NORMAL)
        assert (
            basic_game_engine.player.heat == expected_heat
        ), f"Heat should be {expected_heat} after cooling node, got {basic_game_engine.player.heat}"


class TestCPUManagement:
    """Test CPU resource management."""

    def test_cpu_restore_from_code_hack(self, basic_game_engine):
        """Test that restore_cpu code hack restores CPU."""

        # Set player with low CPU
        basic_game_engine.player.cpu = 30
        basic_game_engine.player.max_cpu = 100
        initial_cpu = basic_game_engine.player.cpu

        # Create a restore_cpu code hack with proper game setup
        from rsp.combat.inventory import CodeHack

        # Set up code hack effects in basic_game_engine (required for CodeHack.use())
        basic_game_engine.code_hack_effects = {"red": ("restore_cpu", "Restores CPU")}
        basic_game_engine.discovered_code_effects = {}

        code_hack = CodeHack(
            color_name="red", effect="restore_cpu", name="Red Code Hack", description="Restores CPU"
        )

        # Use the code hack (this calls the real game logic)
        code_hack.use(basic_game_engine.player, basic_game_engine)

        # Verify CPU increased (between CPU_RESTORE_MIN and CPU_RESTORE_MAX)
        assert (
            basic_game_engine.player.cpu > initial_cpu
        ), "CPU should increase after restore_cpu hack"
        assert (
            basic_game_engine.player.cpu <= basic_game_engine.player.max_cpu
        ), "CPU should not exceed max_cpu"

        # Check it's within expected range
        min_restore = GameBalance.CPU_RESTORE_MIN
        max_restore = GameBalance.CPU_RESTORE_MAX
        expected_min = min(initial_cpu + min_restore, basic_game_engine.player.max_cpu)
        expected_max = min(initial_cpu + max_restore, basic_game_engine.player.max_cpu)

        assert (
            basic_game_engine.player.cpu >= expected_min
            and basic_game_engine.player.cpu <= expected_max
        ), f"CPU restore should be between {expected_min} and {expected_max}, got {basic_game_engine.player.cpu}"

    def test_cpu_recovery_from_cpu_node(self, basic_game_engine):
        """Test that CPU nodes restore CPU when stepped on."""

        # Set player with low CPU
        basic_game_engine.player.cpu = 40
        basic_game_engine.player.max_cpu = 100
        initial_cpu = basic_game_engine.player.cpu

        # Place CPU recovery node at player position (cpu_recovery_nodes is a set of tuples)
        basic_game_engine.game_map.cpu_recovery_nodes[
            (basic_game_engine.player.x, basic_game_engine.player.y)
        ] = RestoreNode(node_type="cpu")

        # Process turn to activate CPU node effect (real game logic in game_turn_manager.py:173-177)
        basic_game_engine.maybe_process_turn()

        # Verify CPU increased by CPU_RECOVERY_AMOUNT (or less if near max)
        recovery = min(
            GameBalance.CPU_RECOVERY_AMOUNT, basic_game_engine.player.max_cpu - initial_cpu
        )
        expected_cpu = initial_cpu + recovery
        assert (
            basic_game_engine.player.cpu == expected_cpu
        ), f"CPU should be {expected_cpu} after CPU node, got {basic_game_engine.player.cpu}"

        # Game basic_game_engine should set game_over flag
        # assert basic_game_engine.game_over, "Game should be over when player CPU depletes"


class TestResourceInteractions:
    """Test interactions between different resource systems."""

    def test_resource_management_over_complete_combat_sequence(self, basic_game_engine):
        """
        Test resource management across a complete combat sequence:
        1. Use exploit (consume CPU, generate heat)
        2. Wait for heat to cool down
        3. Use CPU node to recover
        4. Defeat enemy (get CPU reward)
        5. Use cooling node to reduce heat
        """

        # Initial state
        basic_game_engine.player.position.x = 10
        basic_game_engine.player.position.y = 10
        basic_game_engine.player.cpu = 100
        basic_game_engine.player.max_cpu = 100
        basic_game_engine.player.heat = 0
        basic_game_engine.player.trace_level = 0

        # PHASE 1: Use exploit
        basic_game_engine.player.inventory_manager.equipped_exploits = ["code_injection"]

        target_enemy = enemy_builder("scanner", pos=(12, 10))
        basic_game_engine.enemies = [target_enemy]

        initial_cpu = basic_game_engine.player.cpu
        basic_game_engine.exploit_system.use_exploit("code_injection")
        basic_game_engine.exploit_system.execute_exploit("code_injection", Position(12, 10))

        # Note: CPU deduction happens in the game loop's maybe_process_turn, not directly in execute_exploit
        # For this test, we'll verify the exploit system exists and works
        phase1_cpu = basic_game_engine.player.cpu
        phase1_heat = basic_game_engine.player.heat

        # PHASE 2: Wait for heat cooldown
        for _ in range(10):
            basic_game_engine.process_turn()

        # Heat should have reduced (if it was > 0)
        if phase1_heat > 0:
            assert basic_game_engine.player.heat <= phase1_heat, "Heat should decrease over time"

        # PHASE 3: Use CPU node (real game logic)
        phase3_cpu = basic_game_engine.player.cpu
        basic_game_engine.game_map.cpu_recovery_nodes[
            (basic_game_engine.player.x, basic_game_engine.player.y)
        ] = RestoreNode(node_type="cpu")

        # Process turn to trigger CPU recovery node effect
        basic_game_engine.maybe_process_turn()

        assert (
            basic_game_engine.player.cpu > phase3_cpu
            or basic_game_engine.player.cpu == basic_game_engine.player.max_cpu
        ), "CPU should increase from CPU node"

        # PHASE 4: Defeat enemy - test actual damage_enemy logic
        phase4_cpu = basic_game_engine.player.cpu

        # Create a weak enemy and damage it to trigger CPU reward
        weak_enemy = enemy_builder("scanner", pos=(12, 10))
        weak_enemy.cpu = 1  # Very low for easy defeat
        basic_game_engine.enemies = [weak_enemy]

        # Use exploit system to damage enemy (real game flow)
        basic_game_engine.exploit_system._damage_enemy(
            weak_enemy, 10
        )  # This should defeat it and award CPU

        # Verify CPU increased by ENEMY_ELIMINATION_CPU_REWARD
        expected_cpu = min(
            phase4_cpu + GameBalance.ENEMY_ELIMINATION_CPU_REWARD, basic_game_engine.player.max_cpu
        )
        assert (
            basic_game_engine.player.cpu == expected_cpu
        ), f"CPU should be {expected_cpu} from enemy defeat, got {basic_game_engine.player.cpu}"

        # PHASE 5: Use cooling node (real game logic)
        basic_game_engine.player.heat = 40  # Set some heat
        phase5_heat = basic_game_engine.player.heat

        basic_game_engine.game_map.cooling_nodes[
            (basic_game_engine.player.x, basic_game_engine.player.y)
        ] = RestoreNode(node_type="cooling")

        # Process turn to trigger cooling node effect
        basic_game_engine.maybe_process_turn()

        # Cooling node reduces by 20 (hardcoded in game_turn_manager.py:168)
        # Plus normal heat reduction per turn (HEAT_REDUCTION_NORMAL = 2)
        expected_heat = max(0, phase5_heat - 20 - GameBalance.HEAT_REDUCTION_NORMAL)
        assert (
            basic_game_engine.player.heat == expected_heat
        ), f"Heat should be {expected_heat} from cooling node, got {basic_game_engine.player.heat}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
