#!/usr/bin/env python3
"""
Comprehensive save/load system tests.
Tests SaveGameManager with both mock objects and real game integration.

Covers:
- Basic save/load cycles
- Numpy data type handling
- Corrupted/malformed data recovery
- Enemy states and complex game states
- Temporary effects persistence
- Error recovery and edge cases
- Real game engine integration
"""

import json
import os
import tempfile
from unittest.mock import Mock, patch

import pytest

from rsp.core.config import GameConfig
from rsp.core.engine import GameEngine
from rsp.entities.base import EnemyState, Position
from rsp.entities.characters import Enemy
from rsp.systems.save import SaveGameManager
from tests.fixtures.simple_fixtures import enemy_builder, minimal_mock_game


class TestSaveGameManagerValidation:
    """Test SaveGameManager validation and data type handling."""

    def test_numpy_converter_integer(self):
        """_numpy_converter handles numpy integers."""
        import numpy as np

        numpy_int = np.int32(42)
        result = SaveGameManager._numpy_converter(numpy_int)

        assert result == 42
        assert isinstance(result, int)

    def test_numpy_converter_float(self):
        """_numpy_converter handles numpy floats."""
        import numpy as np

        numpy_float = np.float64(3.14)
        result = SaveGameManager._numpy_converter(numpy_float)

        assert result == 3.14
        assert isinstance(result, float)

    def test_numpy_converter_array(self):
        """_numpy_converter handles numpy arrays."""
        import numpy as np

        numpy_array = np.array([1, 2, 3])
        result = SaveGameManager._numpy_converter(numpy_array)

        assert result == [1, 2, 3]
        assert isinstance(result, list)

    def test_numpy_converter_unsupported_type(self):
        """_numpy_converter raises TypeError for unsupported types."""
        with pytest.raises(TypeError, match="is not JSON serializable"):
            SaveGameManager._numpy_converter({"unsupported": "dict"})

    def test_save_game_none_game_object(self):
        """save_game returns False when game object is None."""
        with patch("logging.error") as mock_log:
            result = SaveGameManager.save_game(None)

            assert result is False
            mock_log.assert_called_with("Cannot save: game object is None")

    def test_save_game_none_player_object(self):
        """save_game returns False when player object is None."""
        mock_game = Mock()
        mock_game.player = None

        with patch("logging.error") as mock_log:
            result = SaveGameManager.save_game(mock_game)

            assert result is False
            mock_log.assert_called_with("Cannot save: player object is None")


class TestSaveLoadBasicCycles:
    """Test basic save/load cycles with mock data."""

    def test_save_load_cycle_basic_data(self):
        """Basic save/load cycle preserves essential data."""
        mock_game = minimal_mock_game()

        with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as temp_file:
            temp_path = temp_file.name

        try:
            with patch.object(SaveGameManager, "_get_save_file_path", return_value=temp_path):
                # Save the game
                save_success = SaveGameManager.save_game(mock_game)
                assert save_success is True

                # Load the game
                loaded_data = SaveGameManager.load_game()
                assert loaded_data is not None

                # Verify key data is preserved
                assert loaded_data["level"] == mock_game.level
                assert loaded_data["player"]["x"] == mock_game.player.x
                assert loaded_data["player"]["cpu"] == mock_game.player.cpu
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_save_load_enemy_state_enum(self):
        """Enemy state enum is properly serialized and deserialized in save/load cycle."""
        enemy = Enemy(Position(10, 10), "scanner")
        enemy.state = EnemyState.ALERT

        mock_game = minimal_mock_game()
        mock_game.enemies = [enemy]

        with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as temp_file:
            temp_path = temp_file.name

        try:
            with patch.object(SaveGameManager, "_get_save_file_path", return_value=temp_path):
                # Save with enum state
                save_success = SaveGameManager.save_game(mock_game)
                assert save_success is True

                # Load the save data
                loaded_data = SaveGameManager.load_game()
                assert loaded_data is not None

                # Verify enemy state was saved as a string
                assert len(loaded_data["enemies"]) == 1
                saved_enemy_state = loaded_data["enemies"][0]["state"]
                assert isinstance(saved_enemy_state, str)
                assert saved_enemy_state == "alert"

        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)


class TestCorruptedDataHandling:
    """Test handling of corrupted save files."""

    def test_load_corrupted_json_syntax_error(self):
        """Loading save with invalid JSON syntax returns None and logs error."""
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".json") as temp_file:
            temp_path = temp_file.name
            temp_file.write("{invalid json syntax: missing brace")

        try:
            with patch.object(SaveGameManager, "_get_save_file_path", return_value=temp_path):
                with patch("logging.error") as mock_log:
                    loaded_data = SaveGameManager.load_game()

                    assert loaded_data is None, "Should return None for corrupted JSON"
                    assert mock_log.called, "Error should be logged"
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_load_empty_file(self):
        """Loading empty save file returns None gracefully."""
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".json") as temp_file:
            temp_path = temp_file.name

        try:
            with patch.object(SaveGameManager, "_get_save_file_path", return_value=temp_path):
                with patch("logging.error"):
                    loaded_data = SaveGameManager.load_game()
                    assert loaded_data is None, "Should return None for empty file"
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_load_missing_required_fields(self):
        """Loading save with missing required fields returns partial data."""
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".json") as temp_file:
            temp_path = temp_file.name
            json.dump({"level": 1}, temp_file)

        try:
            with patch.object(SaveGameManager, "_get_save_file_path", return_value=temp_path):
                loaded_data = SaveGameManager.load_game()

                # System is robust - loads partial data
                assert loaded_data is not None
                assert loaded_data.get("level") == 1
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_load_corrupted_player_data(self):
        """Loading save with invalid player data structure returns None."""
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".json") as temp_file:
            temp_path = temp_file.name
            corrupted_data = {"level": 1, "player": ["not", "a", "dict"], "enemies": []}
            json.dump(corrupted_data, temp_file)

        try:
            with patch.object(SaveGameManager, "_get_save_file_path", return_value=temp_path):
                with patch("logging.error") as mock_log:
                    loaded_data = SaveGameManager.load_game()

                    assert loaded_data is None, "Should return None for corrupted player data"
                    assert mock_log.called, "Error should be logged"
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)


class TestTemporaryEffects:
    """Test saving/loading with active temporary effects on player."""

    def test_save_load_with_temporary_effects(self):
        """Temporary effects persist through save/load."""
        mock_game = minimal_mock_game()
        mock_game.player.temporary_effects = {"armor": 5, "damage": 10}

        with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as temp_file:
            temp_path = temp_file.name

        try:
            with patch.object(SaveGameManager, "_get_save_file_path", return_value=temp_path):
                save_success = SaveGameManager.save_game(mock_game)
                assert save_success is True

                loaded_data = SaveGameManager.load_game()
                assert loaded_data is not None

                # Verify temporary effects were saved
                assert "temporary_effects" in loaded_data["player"]
                loaded_effects = loaded_data["player"]["temporary_effects"]
                assert loaded_effects["armor"] == 5
                assert loaded_effects["damage"] == 10
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_save_load_with_empty_temporary_effects(self):
        """Empty temporary effects dict saves/loads correctly."""
        mock_game = minimal_mock_game()
        mock_game.player.temporary_effects = {}

        with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as temp_file:
            temp_path = temp_file.name

        try:
            with patch.object(SaveGameManager, "_get_save_file_path", return_value=temp_path):
                save_success = SaveGameManager.save_game(mock_game)
                assert save_success is True

                loaded_data = SaveGameManager.load_game()
                assert loaded_data is not None
                assert loaded_data["player"]["temporary_effects"] == {}
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)


class TestComplexEnemyStates:
    """Test saving/loading with enemies in various states."""

    def test_save_load_multiple_enemy_states(self):
        """Enemies with different states all save/load correctly."""
        mock_game = minimal_mock_game()

        # Create enemies in different states
        unaware_enemy = Enemy(Position(10, 10), "patrol")
        unaware_enemy.state = EnemyState.UNAWARE
        unaware_enemy.move_queue = [Position(11, 10), Position(12, 10)]

        alert_enemy = Enemy(Position(15, 15), "scanner")
        alert_enemy.state = EnemyState.ALERT
        alert_enemy.last_seen_player = Position(14, 14)

        hostile_enemy = Enemy(Position(20, 20), "firewall")
        hostile_enemy.state = EnemyState.HOSTILE

        mock_game.enemies = [unaware_enemy, alert_enemy, hostile_enemy]

        with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as temp_file:
            temp_path = temp_file.name

        try:
            with patch.object(SaveGameManager, "_get_save_file_path", return_value=temp_path):
                save_success = SaveGameManager.save_game(mock_game)
                assert save_success is True

                loaded_data = SaveGameManager.load_game()
                assert loaded_data is not None
                assert len(loaded_data["enemies"]) == 3

                # Verify states saved correctly
                states = [e["state"] for e in loaded_data["enemies"]]
                assert "unaware" in states
                assert "alert" in states
                assert "hostile" in states
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_save_load_enemy_with_move_queue(self):
        """Enemy move queue persists through save/load."""
        mock_game = minimal_mock_game()

        enemy = Enemy(Position(10, 10), "patrol")
        enemy.move_queue = [Position(11, 10), Position(12, 10), Position(13, 10)]

        mock_game.enemies = [enemy]

        with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as temp_file:
            temp_path = temp_file.name

        try:
            with patch.object(SaveGameManager, "_get_save_file_path", return_value=temp_path):
                save_success = SaveGameManager.save_game(mock_game)
                assert save_success is True

                loaded_data = SaveGameManager.load_game()
                assert loaded_data is not None

                # Verify move queue saved
                saved_enemy = loaded_data["enemies"][0]
                assert "move_queue" in saved_enemy
                assert len(saved_enemy["move_queue"]) == 3
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)


class TestErrorRecovery:
    """Test save system recovers gracefully from errors."""

    def test_save_with_permission_error(self):
        """Save handles permission errors gracefully."""
        mock_game = minimal_mock_game()

        with patch("builtins.open", side_effect=PermissionError("Permission denied")):
            with patch("logging.error") as mock_log:
                save_success = SaveGameManager.save_game(mock_game)

                assert save_success is False
                assert mock_log.called

    def test_save_with_disk_full_simulation(self):
        """Save handles disk full errors gracefully."""
        mock_game = minimal_mock_game()

        with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as temp_file:
            temp_path = temp_file.name

        try:
            with patch.object(SaveGameManager, "_get_save_file_path", return_value=temp_path):
                with patch(
                    "builtins.open", side_effect=OSError("No space left on device")
                ) as m_open:
                    with patch("rsp.systems.save.time.sleep"):  # skip the real retry delay
                        with patch("logging.error") as mock_log:
                            save_success = SaveGameManager.save_game(mock_game)

                assert save_success is False
                assert mock_log.called
                # OSError is retryable: every attempt opens the temp file once
                assert m_open.call_count == GameConfig.MAX_SAVE_ATTEMPTS
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)


class TestRealGameEngineIntegration:
    """Test save/load with real GameEngine integration.

    Note: File isolation is handled by global_file_isolation fixture in conftest.py.
    Each test automatically gets isolated save/log/metrics directories.
    """

    def test_save_and_load_basic_player_state(self, basic_game_engine):
        """Test that basic player state is preserved through save/load cycle."""
        with patch("rsp.systems.audio.SoundManager"):
            game = basic_game_engine

            # Set dungeon seed and regenerate map for deterministic layout
            game.game_state.dungeon_seed = 42
            game.game_session.generate_procedural_level()

            # Store player spawn position
            saved_x = game.player.x
            saved_y = game.player.y

            # Set player stats
            game.player.cpu = 75
            game.player.max_cpu = 100
            game.player.heat = 40
            game.player.max_heat = 100
            game.player.trace_level = 15
            game.player.ram_total = 12

            # Save the game
            success = SaveGameManager.save_game(game)
            assert success, "Save operation should succeed"

            # Load game into new engine
            loaded_game = GameEngine(load_save=True)

            # Verify player state preserved
            assert loaded_game.player.x == saved_x
            assert loaded_game.player.y == saved_y
            assert loaded_game.player.cpu == 75
            assert loaded_game.player.max_cpu == 100
            assert loaded_game.player.heat == 40
            assert loaded_game.player.max_heat == 100
            assert loaded_game.player.ram_total == 12

    def test_save_and_load_enemy_states(self, basic_game_engine):
        """Test that enemy positions, states, and AI data are preserved."""
        with patch("rsp.systems.audio.SoundManager"):
            game = basic_game_engine

            game.game_state.dungeon_seed = 42
            game.game_session.generate_procedural_level()

            # Create enemies with various states
            scanner = enemy_builder("scanner", pos=(10, 10))
            scanner.state = EnemyState.ALERT
            scanner.alert_timer = 3
            scanner.last_seen_player = Position(15, 15)

            patrol = enemy_builder("patrol", pos=(20, 20))
            patrol.state = EnemyState.HOSTILE
            patrol.patrol_points = [Position(20, 20), Position(25, 20), Position(25, 25)]
            patrol.patrol_index = 1

            bot = enemy_builder("bot", pos=(5, 5))
            bot.state = EnemyState.UNAWARE
            bot.disabled_turns = 2

            game.enemy_manager.enemies = [scanner, patrol, bot]

            # Save the game
            success = SaveGameManager.save_game(game)
            assert success

            # Load game
            loaded_game = GameEngine(load_save=True)

            # Verify enemy count
            assert len(loaded_game.enemy_manager.enemies) == 3

            # Verify enemies by position
            loaded_enemies = {
                (e.position.x, e.position.y): e for e in loaded_game.enemy_manager.enemies
            }

            loaded_scanner = loaded_enemies.get((10, 10))
            assert loaded_scanner is not None
            assert loaded_scanner.state is EnemyState.ALERT
            assert loaded_scanner.alert_timer == 3
            assert loaded_scanner.last_seen_player == Position(15, 15)

            loaded_patrol = loaded_enemies.get((20, 20))
            assert loaded_patrol is not None
            assert loaded_patrol.state is EnemyState.HOSTILE
            assert loaded_patrol.patrol_index == 1
            assert len(loaded_patrol.patrol_points) == 3

            loaded_bot = loaded_enemies.get((5, 5))
            assert loaded_bot is not None
            assert loaded_bot.state is EnemyState.UNAWARE
            assert loaded_bot.disabled_turns == 2

    def test_save_and_load_temporary_effects_integration(self, basic_game_engine):
        """Test that player temporary effects are preserved."""
        with patch("rsp.systems.audio.SoundManager"):
            game = basic_game_engine

            # Set various temporary effects
            game.player.temporary_effects = {
                "speed_boost_turns": 5,
                "movement_slowed_turns": 0,
                "enhanced_vision_turns": 3,
                "exploit_efficiency_turns": 2,
                "traffic_masquerade_turns": 1,
                "virus_turns": 0,
            }
            game.player.speed_moves_remaining = 2

            success = SaveGameManager.save_game(game)
            assert success

            loaded_game = GameEngine(load_save=True)

            # Verify temporary effects preserved
            effects = loaded_game.player.temporary_effects
            assert effects["speed_boost_turns"] == 5
            assert effects["enhanced_vision_turns"] == 3
            assert effects["exploit_efficiency_turns"] == 2
            assert effects["traffic_masquerade_turns"] == 1
            assert loaded_game.player.speed_moves_remaining == 2

    def test_save_and_load_complex_gameplay_scenario(self, basic_game_engine):
        """Integration test: Complex gameplay scenario with multiple systems active."""
        with patch("rsp.systems.audio.SoundManager"):
            game = basic_game_engine

            # Set dungeon seed for deterministic map
            game.game_state.dungeon_seed = 42

            # Complex player state
            game.player.x = 35
            game.player.y = 28
            game.player.cpu = 65
            game.player.max_cpu = 120
            game.player.heat = 55
            game.player.trace_level = 20
            game.player.ram_total = 16
            game.player.speed_moves_remaining = 1
            game.player.temporary_effects = {
                "speed_boost_turns": 3,
                "enhanced_vision_turns": 5,
                "exploit_efficiency_turns": 2,
                "traffic_masquerade_turns": 0,
                "movement_slowed_turns": 0,
                "virus_turns": 0,
            }

            # Multiple enemies
            scanner = enemy_builder("scanner", pos=(30, 25))
            scanner.state = EnemyState.HOSTILE
            scanner.last_seen_player = Position(35, 28)

            patrol = enemy_builder("patrol", pos=(15, 15))
            patrol.state = EnemyState.ALERT
            patrol.patrol_points = [Position(15, 15), Position(20, 15), Position(20, 20)]
            patrol.patrol_index = 2

            bot = enemy_builder("bot", pos=(40, 40))
            bot.state = EnemyState.UNAWARE

            game.enemy_manager.enemies = [scanner, patrol, bot]

            # Game effects
            game.game_state.threat_scan_turns = 5
            game.game_state.noise_locations = [Position(25, 30), Position(10, 10)]
            game.game_state.distraction_points = {Position(22, 22): 4}

            # Level progression
            game.game_state.level = 1
            game.game_state.turn = 100
            game.game_state.admin_spawned = False

            # Map items
            game.game_map.gateway = Position(45, 45)

            # Save complex state
            success = SaveGameManager.save_game(game)
            assert success

            # Load into new game
            loaded_game = GameEngine(load_save=True)

            # Verify critical state preserved
            assert loaded_game.player.x == 35 and loaded_game.player.y == 28
            assert loaded_game.player.cpu == 65
            assert loaded_game.player.heat == 55
            assert loaded_game.player.temporary_effects["speed_boost_turns"] == 3
            assert len(loaded_game.enemy_manager.enemies) == 3
            assert loaded_game.game_state.level == 1
            assert loaded_game.game_state.turn == 100
            assert loaded_game.game_state.threat_scan_turns == 5
            assert len(loaded_game.game_state.noise_locations) == 2

    def test_load_when_save_doesnt_exist(self):
        """Test that load handles missing save file gracefully."""
        if SaveGameManager.save_exists():
            SaveGameManager.delete_save()

        save_data = SaveGameManager.load_game()
        assert save_data is None

    def test_save_file_timestamp(self, basic_game_engine):
        """Test that save file includes valid timestamp."""
        with patch("rsp.systems.audio.SoundManager"):
            game = basic_game_engine

            success = SaveGameManager.save_game(game)
            assert success

            timestamp = SaveGameManager.get_save_timestamp()

            assert timestamp is not None
            assert isinstance(timestamp, str)
            assert len(timestamp) > 0

    def test_save_atomic_write_safety(self, basic_game_engine):
        """Test that save uses atomic write (temp file + rename) for safety."""
        with patch("rsp.systems.audio.SoundManager"):
            game = basic_game_engine

            success = SaveGameManager.save_game(game)
            assert success

            # Verify no temp file left behind
            temp_file = SaveGameManager._get_save_file_path() + ".tmp"
            assert not os.path.exists(temp_file)

            # Verify actual save file exists
            assert SaveGameManager.save_exists()

    def test_enemy_behavioral_fidelity_after_load(self, basic_game_engine):
        """Test that enemy AI behavior is consistent after save/load cycle.

        This test verifies behavioral fidelity, not just data preservation.
        An ALERT enemy should investigate the same location after loading.
        """
        with patch("rsp.systems.audio.SoundManager"):
            game = basic_game_engine

            game.game_state.dungeon_seed = 123
            game.game_session.generate_procedural_level()

            # Create an ALERT enemy with a clear target
            enemy = enemy_builder("hunter", pos=(20, 20))  # scanners are STATIC and never move
            enemy.state = EnemyState.ALERT
            enemy.last_seen_player = Position(25, 20)  # Target to investigate
            enemy.alert_timer = 10  # Long timer
            enemy.move_queue = []  # Will be populated by AI

            game.enemy_manager.enemies = [enemy]

            # Move player far away so enemy investigates last_seen position
            game.player.x = 5
            game.player.y = 5

            # Record initial position
            initial_x, initial_y = enemy.x, enemy.y

            # Save game
            success = SaveGameManager.save_game(game)
            assert success

            # Load into new engine
            loaded_game = GameEngine(load_save=True)

            # Find the loaded enemy
            loaded_enemy = loaded_game.enemy_manager.enemies[0]
            assert loaded_enemy.state == EnemyState.ALERT

            # Run the same turns on the original and the reloaded game: the enemy must
            # behave identically, and it must actually move (otherwise nothing is compared).
            # Same RNG seed for both runs: AI choices are random, so this isolates save/load.
            import random

            def run(engine, tracked):
                random.seed(2024)
                path = []
                for _ in range(4):
                    engine.process_turn()
                    path.append((tracked.x, tracked.y, tracked.state))
                return path

            original_path = run(game, enemy)
            loaded_path = run(loaded_game, loaded_enemy)

            assert any(
                (x, y) != (initial_x, initial_y) for x, y, _ in original_path
            ), "scenario broken: the ALERT enemy never moved"
            assert loaded_path == original_path


class TestFullStateRoundTrip:
    """Every persisted field must come back after save -> GameEngine(load_save=True).

    Uses a seeded level so the regenerated map has the same nodes and blind spots.
    """

    def _seeded(self, game, seed=4242):
        game.game_state.dungeon_seed = seed
        game.game_session.generate_procedural_level()
        return game

    def _floor_tiles(self, game, count):
        """Walkable tiles away from the player, for placing map items."""
        tiles = []
        for x in range(2, game.game_map.width - 2):
            for y in range(2, game.game_map.height - 2):
                pos = Position(x, y)
                if not game.game_map.is_wall(pos) and (x, y) != (game.player.x, game.player.y):
                    tiles.append((x, y))
                    if len(tiles) == count:
                        return tiles
        raise AssertionError("not enough floor tiles")

    def test_inventory_and_map_state_round_trip(self, basic_game_engine):
        from rsp.combat.inventory import CodeHack, ExploitItem, StoryFragment
        from rsp.core.data import GameData

        with patch("rsp.systems.audio.SoundManager"):
            game = self._seeded(basic_game_engine)
            frag_tile, explored_a, explored_b, revealed = self._floor_tiles(game, 4)

            # Inventory: a stacked, discovered code hack and an exploit
            color = next(iter(game.code_hack_effects))
            effect = game.code_hack_effects[color][0]
            hack = CodeHack(
                color_name=color, effect=effect, name="Test Code", description="d", quantity=2
            )
            hack.discovered = True
            game.discovered_code_effects = {color: effect}  # discovered status syncs from this
            game.player.inventory_manager.items = [
                hack,
                ExploitItem("threat_scan", GameData.EXPLOITS["threat_scan"]),
            ]

            # Map state
            game.game_map.story_fragments = {frag_tile: StoryFragment(3)}
            game.game_map.explored_tiles = {explored_a, explored_b}
            game.game_map.last_known_enemy_positions = {77: (Position(*explored_a), 12)}
            game.game_state.revealed_special_nodes = {revealed: "cooling"}
            game.game_state.distraction_points = {Position(*explored_b): 4}

            # A20 used blind spot and A13 node capacity (nodes come back with the seed)
            used_spot = next(iter(game.game_map.blind_spots))
            game.game_map.blind_spots.discard(used_spot)
            game.game_map.used_blind_spots = {used_spot}
            assert game.game_map.cooling_nodes, "seeded level should have a cooling node"
            node_pos, node = next(iter(game.game_map.cooling_nodes.items()))
            node.used_capacity = 7

            assert SaveGameManager.save_game(game)
            loaded = GameEngine(load_save=True)

            items = loaded.player.inventory_manager.items
            assert [type(i).__name__ for i in items] == ["CodeHack", "ExploitItem"]
            assert (
                items[0].color_name,
                items[0].effect,
                items[0].quantity,
                items[0].discovered,
            ) == (
                color,
                effect,
                2,
                True,
            )
            assert items[1].exploit_key == "threat_scan"
            assert loaded.discovered_code_effects == {color: effect}

            lmap = loaded.game_map
            assert {pos: f.fragment_index for pos, f in lmap.story_fragments.items()} == {
                frag_tile: 3
            }
            assert lmap.explored_tiles == {explored_a, explored_b}
            assert lmap.last_known_enemy_positions == {77: (Position(*explored_a), 12)}
            assert loaded.game_state.revealed_special_nodes == {revealed: "cooling"}
            assert loaded.game_state.distraction_points == {Position(*explored_b): 4}
            assert lmap.used_blind_spots == {used_spot}
            assert used_spot not in lmap.blind_spots, "used blind spot must stay consumed"
            assert lmap.cooling_nodes[node_pos].used_capacity == 7

    def test_unknown_exploit_in_save_is_dropped(self, basic_game_engine):
        from rsp.combat.inventory import ExploitItem
        from rsp.core.data import GameData

        with patch("rsp.systems.audio.SoundManager"):
            game = self._seeded(basic_game_engine)
            game.player.inventory_manager.items = [
                ExploitItem("threat_scan", GameData.EXPLOITS["threat_scan"])
            ]
            assert SaveGameManager.save_game(game)

            path = SaveGameManager._get_save_file_path()
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            data["player"]["inventory_items"][0]["exploit_key"] = "removed_exploit"
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f)

            with patch("logging.warning") as warn:
                loaded = GameEngine(load_save=True)
            assert loaded.player.inventory_manager.items == []
            assert any("removed_exploit" in str(c) for c in warn.call_args_list)

    def test_save_with_player_in_wall_is_refused(self, basic_game_engine):
        """A save whose player position is a wall on the regenerated map is incompatible."""
        from rsp.systems.persistence import GameStatePersistence

        with patch("rsp.systems.audio.SoundManager"):
            game = self._seeded(basic_game_engine)
            assert SaveGameManager.save_game(game)
            wall_x, wall_y = next(iter(game.game_map.walls))

            path = SaveGameManager._get_save_file_path()
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            data["player"]["x"], data["player"]["y"] = wall_x, wall_y
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f)

            assert GameStatePersistence(game).load_from_save() is False

    def test_structurally_corrupt_save_returns_false(self, basic_game_engine):
        """Valid JSON missing required sections must not crash the load."""
        from rsp.systems.persistence import GameStatePersistence

        path = SaveGameManager._get_save_file_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"level": 1, "dungeon_seed": 5}, f)  # no "player" section

        with patch("logging.error") as err:
            assert GameStatePersistence(basic_game_engine).load_from_save() is False
        assert any("Failed to restore game state" in str(c) for c in err.call_args_list)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
