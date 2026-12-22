"""
Critical level progression integration tests.

Tests the complete level progression workflow including:
- Level 1 to 2 transition
- Level 2 to 3 transition
- Level 3 completion and game victory
- Map generation, enemy placement, item placement
- Game state persistence through level changes
- Audio transitions between levels
- Network configuration scaling
"""

import copy
from unittest.mock import Mock

from rsp.core.config import GameConfig, GameSettings
from rsp.core.engine import GameEngine
from rsp.entities.base import EnemyState, Position

# Centre of the fixed spawn room (2, 2, 8, 8) where every new level places the player
SPAWN_CENTER = (6, 6)


class TestLevelProgressionCritical:
    """Test critical level progression functionality."""

    def test_level_1_to_2_progression_complete_workflow(self, basic_game_engine):
        """Test complete level 1 to 2 progression workflow."""

        # Verify initial state
        assert basic_game_engine.level == 1
        assert not basic_game_engine.game_over

        engine = basic_game_engine

        # Snapshot level 1 so we can prove level 2 is a new level, not the old one
        initial_turn = engine.turn
        initial_cpu = engine.player.cpu
        old_walls = set(engine.game_map.walls)
        old_gateway = (engine.game_map.gateway.x, engine.game_map.gateway.y)
        # Keep the old enemy objects alive so their ids cannot be reused
        old_enemies = list(engine.enemies)
        old_enemy_ids = {id(e) for e in old_enemies}
        old_player_pos = (engine.player.x, engine.player.y)
        assert old_player_pos != SPAWN_CENTER, "fixture must not start at the spawn point"

        engine.next_level()

        assert engine.level == 2
        assert not engine.game_over

        # New map: different walls and a moved gateway
        assert set(engine.game_map.walls) != old_walls, "level 2 reused the level 1 walls"
        new_gateway = (engine.game_map.gateway.x, engine.game_map.gateway.y)
        assert new_gateway != old_gateway, "level 2 reused the level 1 gateway"

        # Player placed at the spawn room centre, on a floor tile
        assert (engine.player.x, engine.player.y) == SPAWN_CENTER
        assert SPAWN_CENTER not in engine.game_map.walls

        # Fresh enemies, scaled to the level 2 network config
        assert {id(e) for e in engine.enemies}.isdisjoint(old_enemy_ids)
        assert len(engine.enemies) == GameConfig.NETWORK_CONFIGS()[2]["enemies"]

        # CPU carries over; trace resets for the new network; turns keep counting
        assert engine.player.cpu == initial_cpu
        assert engine.player.trace_level == 0
        assert engine.turn >= initial_turn

        # Verify level 2 music was triggered
        basic_game_engine.sound_manager.play_music.assert_called()
        music_calls = [
            call
            for call in basic_game_engine.sound_manager.play_music.call_args_list
            if "level2" in str(call)
        ]
        assert len(music_calls) > 0

    def test_level_2_to_3_progression_with_increased_difficulty(self, basic_game_engine):
        """Test level 2 to 3 progression with difficulty scaling."""
        configs = GameConfig.NETWORK_CONFIGS()
        # The difficulty curve this test relies on: each level has more enemies
        assert configs[1]["enemies"] < configs[2]["enemies"] < configs[3]["enemies"]

        # Count the enemies actually placed on each level, not the config values
        placed = {1: len(basic_game_engine.enemies)}
        basic_game_engine.next_level()
        assert basic_game_engine.level == 2
        placed[2] = len(basic_game_engine.enemies)
        basic_game_engine.next_level()
        assert basic_game_engine.level == 3
        assert not basic_game_engine.game_over
        placed[3] = len(basic_game_engine.enemies)

        for level in (1, 2, 3):
            assert placed[level] == configs[level]["enemies"], (
                f"level {level}: placed {placed[level]} enemies, "
                f"config says {configs[level]['enemies']}"
            )

        # Verify level 3 music
        basic_game_engine.sound_manager.play_music.assert_called()
        music_calls = [
            call
            for call in basic_game_engine.sound_manager.play_music.call_args_list
            if "level3" in str(call)
        ]
        assert len(music_calls) > 0

    def test_level_3_completion_triggers_victory(self, basic_game_engine):
        """Test that completing level 3 triggers game victory."""
        # Start at level 3 for this test
        basic_game_engine.next_level()  # Go to level 2
        basic_game_engine.next_level()  # Go to level 3
        assert basic_game_engine.level == 3

        # Progress beyond level 3
        basic_game_engine.next_level()

        # Verify game victory
        assert basic_game_engine.level == 4
        assert basic_game_engine.game_over

        # Verify victory message was displayed
        recent_messages = basic_game_engine.message_log.get_recent_messages(5)
        victory_messages = [msg for msg in recent_messages if "BREAKTHROUGH" in msg.text]
        assert len(victory_messages) > 0

        # Verify victory music
        victory_music_calls = [
            call
            for call in basic_game_engine.sound_manager.play_music.call_args_list
            if "victory" in str(call)
        ]
        assert len(victory_music_calls) > 0

    def test_level_progression_preserves_player_inventory(self, basic_game_engine):
        """Test that level progression preserves player inventory and exploits."""

        # Add items to player inventory
        initial_exploits = copy.deepcopy(
            basic_game_engine.player.inventory_manager.equipped_exploits
        )
        initial_inventory_count = len(basic_game_engine.player.inventory_manager.items)

        # Add a test exploit to player
        if "system_hop" not in basic_game_engine.player.inventory_manager.equipped_exploits:
            basic_game_engine.player.inventory_manager.equipped_exploits.append("system_hop")

        # Progress level
        basic_game_engine.next_level()

        # Verify inventory preserved
        assert len(basic_game_engine.player.inventory_manager.items) >= initial_inventory_count
        assert "system_hop" in basic_game_engine.player.inventory_manager.equipped_exploits

        # Verify initial exploits are preserved
        for exploit in initial_exploits:
            assert exploit in basic_game_engine.player.inventory_manager.equipped_exploits

    def test_level_progression_error_handling(self, basic_game_engine):
        """Test error handling during level progression."""

        # Mock level generator to raise an exception
        original_generate = basic_game_engine.level_generator.generate_level
        basic_game_engine.level_generator.generate_level = Mock(side_effect=Exception("Test error"))

        initial_level = basic_game_engine.level

        # Attempt level progression
        basic_game_engine.next_level()

        # Verify error handling - level should revert
        assert basic_game_engine.level == initial_level

        # Verify error message was displayed
        recent_messages = basic_game_engine.message_log.get_recent_messages(3)
        error_messages = [msg for msg in recent_messages if "Network error" in msg.text]
        assert len(error_messages) > 0

        # Restore original method
        basic_game_engine.level_generator.generate_level = original_generate

    def test_save_system_integration_during_level_progression(self, basic_game_engine):
        """Test save system works correctly during level progression."""

        # Mock save system
        basic_game_engine.save_manager = Mock()
        basic_game_engine.auto_save = Mock()

        # Progress level
        basic_game_engine.next_level()

        # Verify auto-save was called
        basic_game_engine.auto_save.assert_called()

    def test_enemy_placement_and_state_reset_on_new_level(self, basic_game_engine):
        """Test that enemies are properly placed and have correct initial state on new level."""

        # Progress to next level
        basic_game_engine.next_level()

        # Verify enemies were placed
        assert len(basic_game_engine.enemies) > 0

        # Verify all enemies have proper initial state
        for enemy in basic_game_engine.enemies:
            assert enemy.state == EnemyState.UNAWARE
            assert isinstance(enemy.position, Position)
            assert enemy.position.x >= 0 and enemy.position.x < GameConfig.MAP_WIDTH
            assert enemy.position.y >= 0 and enemy.position.y < GameConfig.MAP_HEIGHT
            assert hasattr(enemy, "type")

    def test_map_features_generation_across_levels(self, basic_game_engine):
        """Test that essential map features are generated on each level."""

        for target_level in [1, 2, 3]:
            basic_game_engine.level = target_level - 1  # Set to previous level
            basic_game_engine.next_level()  # Progress to target level

            # Verify map exists
            assert basic_game_engine.game_map is not None

            # Verify map has proper dimensions
            assert basic_game_engine.game_map.width == GameConfig.MAP_WIDTH
            assert basic_game_engine.game_map.height == GameConfig.MAP_HEIGHT

            # Verify some walls were created
            assert len(basic_game_engine.game_map.walls) > 0

            # Verify borders were created (should have walls around edges)
            # Check corners are walls
            assert (0, 0) in basic_game_engine.game_map.walls  # Top-left corner
            assert (
                GameConfig.MAP_WIDTH - 1,
                0,
            ) in basic_game_engine.game_map.walls  # Top-right corner
            assert (
                0,
                GameConfig.MAP_HEIGHT - 1,
            ) in basic_game_engine.game_map.walls  # Bottom-left corner
            assert (
                GameConfig.MAP_WIDTH - 1,
                GameConfig.MAP_HEIGHT - 1,
            ) in basic_game_engine.game_map.walls  # Bottom-right corner


class TestLevelGenerationCritical:
    """Test critical level generation functionality."""

    def test_deterministic_level_generation_with_same_seed(self):
        """Test that level generation is deterministic with the same seed."""
        # Create two engines with muted audio
        from unittest.mock import Mock

        mock_sound = Mock()
        settings = GameSettings()
        settings.master_volume = 0.0
        settings.sfx_volume = 0.0

        engine1 = GameEngine(sound_manager=mock_sound, settings=settings)
        engine2 = GameEngine(sound_manager=mock_sound, settings=settings)

        # Set same seed for both engines
        test_seed = 12345
        engine1.game_state.dungeon_seed = test_seed
        engine2.game_state.dungeon_seed = test_seed

        # Generate level 2 in both engines
        engine1.level = 1
        engine1.next_level()

        engine2.level = 1
        engine2.next_level()

        # Same dungeon seed must give the same level 2, exactly
        assert len(engine1.game_map.walls) > 0
        assert engine1.game_map.walls == engine2.game_map.walls
        assert sorted((e.x, e.y) for e in engine1.enemies) == sorted(
            (e.x, e.y) for e in engine2.enemies
        )

    def test_player_spawning_in_valid_location(self, basic_game_engine):
        """Test that player spawns in a valid location on new levels."""

        for level in [1, 2, 3]:
            basic_game_engine.level = level - 1
            basic_game_engine.next_level()

            # Verify player is in bounds
            assert 0 <= basic_game_engine.player.x < GameConfig.MAP_WIDTH
            assert 0 <= basic_game_engine.player.y < GameConfig.MAP_HEIGHT

            # Verify player is not in a wall
            player_pos = (basic_game_engine.player.x, basic_game_engine.player.y)
            assert (
                player_pos not in basic_game_engine.game_map.walls
            ), f"Player spawned in wall at level {level}"

            # Verify player has some free space around them (not completely boxed in)
            adjacent_positions = [
                (basic_game_engine.player.x + dx, basic_game_engine.player.y + dy)
                for dx in [-1, 0, 1]
                for dy in [-1, 0, 1]
                if dx != 0 or dy != 0
            ]

            valid_adjacent = 0
            for x, y in adjacent_positions:
                if (
                    0 <= x < GameConfig.MAP_WIDTH
                    and 0 <= y < GameConfig.MAP_HEIGHT
                    and (x, y) not in basic_game_engine.game_map.walls
                ):
                    valid_adjacent += 1

            assert valid_adjacent > 0, f"Player has no valid adjacent positions at level {level}"

    def test_enemy_spawning_constraints_and_distribution(self, basic_game_engine):
        """Test enemy spawning follows proper constraints and distribution."""

        for level in [1, 2, 3]:
            basic_game_engine.level = level - 1
            basic_game_engine.next_level()

            # Verify enemies exist
            assert len(basic_game_engine.enemies) > 0, f"No enemies spawned at level {level}"

            # Verify all enemies are in valid positions
            for enemy in basic_game_engine.enemies:
                assert 0 <= enemy.x < GameConfig.MAP_WIDTH
                assert 0 <= enemy.y < GameConfig.MAP_HEIGHT

                # Enemy should not be in wall
                enemy_pos = (enemy.x, enemy.y)
                assert (
                    enemy_pos not in basic_game_engine.game_map.walls
                ), f"Enemy spawned in wall at level {level}"

                # Enemy should not be on top of player
                assert (
                    enemy.x != basic_game_engine.player.x or enemy.y != basic_game_engine.player.y
                ), f"Enemy spawned on player at level {level}"

            # Verify no two enemies occupy same position
            positions = [(e.x, e.y) for e in basic_game_engine.enemies]
            assert len(positions) == len(
                set(positions)
            ), f"Multiple enemies at same position in level {level}"

            # Verify enemy distribution is reasonable (not all clumped in one area)
            if len(basic_game_engine.enemies) >= 3:
                x_coords = [e.x for e in basic_game_engine.enemies]
                y_coords = [e.y for e in basic_game_engine.enemies]

                x_spread = max(x_coords) - min(x_coords)
                y_spread = max(y_coords) - min(y_coords)

                # Enemies should be distributed across a reasonable area
                assert x_spread >= 3, f"Enemies too clustered horizontally at level {level}"
                assert y_spread >= 3, f"Enemies too clustered vertically at level {level}"
