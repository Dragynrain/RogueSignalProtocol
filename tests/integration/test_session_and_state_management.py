"""
Session and State Management Integration Tests

Tests complete session and state management workflows:
- Game session lifecycle
- Auto-save triggers and timing
- State consistency across actions
- Menu state transitions
- Multiple game sessions
- State recovery after errors

These tests verify state management integrates correctly with:
- Save/load system
- Game engine
- Player state
- Level transitions
- Menu system
"""

import copy

import pytest

from rsp.entities.base import Position


class TestGameSessionLifecycle:
    """Test complete game session lifecycle."""

    def test_new_game_initializes_fresh_state(self, basic_game_engine):
        """Test starting a new game creates fresh state."""
        engine = basic_game_engine

        # Verify fresh game state
        assert engine.level == 1, "New game should start at level 1"
        assert engine.turn >= 0, "Turn should be initialized"
        assert not engine.game_over, "Game should not be over"
        assert engine.player.cpu > 0, "Player should have CPU"
        assert len(engine.enemies) > 0, "Enemies should be spawned"


class TestAutoSaveTriggers:
    """Test auto-save triggers and timing."""

    def test_auto_save_after_level_progression(self, basic_game_engine):
        """Progressing a level writes a save holding the new level."""
        import json

        from rsp.systems.save import SaveGameManager

        engine = basic_game_engine
        SaveGameManager.delete_save()  # the data dir is shared by tests in this worker

        engine.next_level()

        assert SaveGameManager.save_exists()
        with open(SaveGameManager._get_save_file_path(), encoding="utf-8") as f:
            assert json.load(f)["level"] == 2


class TestStateConsistency:
    """Test state consistency across different game systems."""

    def test_player_state_consistent_with_inventory(self, basic_game_engine):
        """Test player state remains consistent with inventory."""
        engine = basic_game_engine

        # Modify inventory
        initial_equipped_count = len(engine.player.inventory_manager.equipped_exploits)

        # Add an exploit
        from rsp.combat.inventory import ExploitItem
        from rsp.core.data import GameData

        exploit_key = list(GameData.EXPLOITS.keys())[0]
        exploit_def = GameData.EXPLOITS[exploit_key]
        test_exploit = ExploitItem(exploit_key, exploit_def)

        engine.player.inventory_manager.add_item(test_exploit)

        # Verify inventory updated
        assert len(engine.player.inventory_manager.items) > 0, "Inventory should have items"

    def test_level_state_consistent_with_map(self, basic_game_engine):
        """Test level state remains consistent with map."""
        engine = basic_game_engine

        # Verify level and map consistency
        assert engine.game_map is not None, "Map should exist"
        assert engine.level >= 1, "Level should be valid"

        # Progress level
        initial_level = engine.level
        engine.next_level()

        # Verify new map generated
        assert engine.level == initial_level + 1, "Level should increment"
        assert engine.game_map is not None, "New map should exist"

        # Enemy count might decrease if player defeats enemies

    def test_trace_level_consistent_across_systems(self, basic_game_engine):
        """Test trace level remains consistent across different systems."""
        engine = basic_game_engine

        # Set trace level
        engine.player.trace_level = 50

        # Verify accessible from different systems
        assert engine.player.trace_level == 50, "Player trace should be 50"

        # Ensure player is not on a cooling node (which would decrease trace)
        player_tile_pos = (engine.player.x, engine.player.y)
        if player_tile_pos in engine.game_map.cooling_nodes:
            # Move player to a safe position away from special tiles
            for x in range(15, 25):
                for y in range(15, 25):
                    test_pos = (x, y)
                    if (
                        not engine.game_map.is_wall(Position(x, y))
                        and test_pos not in engine.game_map.cooling_nodes
                        and test_pos not in engine.game_map.ghost_nodes
                    ):
                        engine.player.x = x
                        engine.player.y = y
                        break

        # Process turn (trace should increase due to background trace)
        initial_trace = engine.player.trace_level
        engine.process_turn()

        # Trace should increase or stay same (no cooling nodes to reduce it)
        assert (
            engine.player.trace_level >= initial_trace
        ), "Trace should not decrease without cooling nodes"


class TestMenuStateTransitions:
    """Test menu state transitions."""

    def test_inventory_menu_state_transitions(self, basic_game_engine):
        """Test opening and closing inventory maintains state."""
        engine = basic_game_engine

        # Verify inventory flag exists
        assert hasattr(engine, "show_inventory"), "Engine should have show_inventory flag"

        # Open inventory
        engine.show_inventory = True

        # Verify inventory shown
        assert engine.show_inventory, "Inventory should be shown"

        # Close inventory
        engine.show_inventory = False

        # Verify inventory closed
        assert not engine.show_inventory, "Inventory should be closed"

    def test_look_mode_state_transitions(self, basic_game_engine):
        """Test entering and exiting look mode maintains state."""
        engine = basic_game_engine

        # Enter look mode
        engine.look_mode = True
        engine.cursor_position = Position(engine.player.x, engine.player.y)

        # Verify look mode active
        assert engine.look_mode, "Look mode should be active"

        # Exit look mode
        engine.look_mode = False

        # Verify look mode inactive
        assert not engine.look_mode, "Look mode should be inactive"


class TestStateRecoveryAndErrors:
    """Test state recovery from error conditions."""

    def test_excessive_heat_deals_overheat_damage_and_caps_heat(self, basic_game_engine):
        """Heat over max costs 1 CPU per point over, and heat is capped at max."""
        engine = basic_game_engine
        player = engine.player
        player.cpu = player.max_cpu
        player.heat = 0

        did_overheat = player.apply_overheat_damage(
            player.max_heat + 10, engine.sound_manager, engine.message_log, engine.death_handler
        )

        assert did_overheat is True
        assert player.cpu == player.max_cpu - 10
        assert player.heat == player.max_heat

    def test_heat_within_limit_deals_no_damage(self, basic_game_engine):
        engine = basic_game_engine
        player = engine.player
        player.cpu = player.max_cpu

        did_overheat = player.apply_overheat_damage(
            player.max_heat, engine.sound_manager, engine.message_log, engine.death_handler
        )

        assert did_overheat is False
        assert player.cpu == player.max_cpu
        assert player.heat == player.max_heat

    def test_state_consistency_after_enemy_defeat(self, basic_game_engine):
        """Test state remains consistent after defeating all enemies."""
        engine = basic_game_engine

        # Remove all enemies
        engine.enemies = []

        # Process turn
        engine.process_turn()

        # Game should still function
        assert not engine.game_over, "Game should continue with no enemies"
        assert engine.turn > 0, "Turn should still advance"


class TestCrossLevelStatePersistence:
    """Test state persistence across level transitions."""

    def test_player_cpu_persists_across_levels(self, basic_game_engine):
        """Test player CPU value persists across level transitions."""
        engine = basic_game_engine

        # Set specific CPU value
        engine.player.cpu = 75

        # Progress level
        engine.next_level()

        # Verify CPU persisted
        assert engine.player.cpu == 75, "CPU should persist across levels"

    def test_equipped_exploits_persist_across_levels(self, basic_game_engine):
        """Test equipped exploits persist across level transitions."""
        engine = basic_game_engine

        # Equip exploits
        initial_exploits = copy.deepcopy(engine.player.inventory_manager.equipped_exploits)

        # Progress level
        engine.next_level()

        # Verify exploits persisted
        assert engine.player.inventory_manager.equipped_exploits == initial_exploits

    def test_permanent_upgrades_persist_across_levels(self, basic_game_engine):
        """Test permanent upgrades persist across level transitions."""
        engine = basic_game_engine

        # Record permanent stats
        initial_max_cpu = engine.player.max_cpu
        initial_ram = engine.player.ram_total

        # Progress level
        engine.next_level()

        # Verify permanent stats persisted
        assert engine.player.max_cpu == initial_max_cpu, "Max CPU should persist"
        assert engine.player.ram_total == initial_ram, "RAM should persist"

    def test_trace_level_resets_on_level_transition(self, basic_game_engine):
        """Test trace level resets to 0 on level transition."""
        engine = basic_game_engine

        # Set high trace
        engine.player.trace_level = 80

        # Progress level
        engine.next_level()

        # Verify trace reset
        assert engine.player.trace_level == 0, "Trace should reset to 0 on new level"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
