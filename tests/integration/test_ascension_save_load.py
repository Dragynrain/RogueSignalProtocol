#!/usr/bin/env python3
"""
Integration tests for Ascension Save/Load System (Phase 5).

Tests save/load of ascension state. The full round-trip of used blind spots and
node capacity is in tests/integration/test_save_load.py::TestFullStateRoundTrip.
"""

import json
from unittest.mock import MagicMock

import pytest

from rsp.systems.persistence import GameStatePersistence
from rsp.systems.save import SaveGameManager


class TestAscensionSaveLoadRoundtrip:
    """Test ascension state survives save/load cycle."""

    @pytest.fixture
    def mock_game_engine(self):
        """Create a mock game engine with ascension state."""
        game = MagicMock()
        game.ascension_level = 7
        game.player = MagicMock()
        game.player.x = 10
        game.player.y = 15
        game.player.cpu = 80
        game.player.max_cpu = 100
        game.player.heat = 25
        game.player.max_heat = 100
        game.player.trace_level = 30.0
        game.player.ram_total = 8
        game.player.speed_moves_remaining = 0
        game.player.temporary_effects = {}
        game.player.inventory_manager = MagicMock()
        game.player.inventory_manager.equipped_exploits = []
        game.player.inventory_manager.items = []
        game.player.last_position = MagicMock()
        game.player.last_position.x = 10
        game.player.last_position.y = 15

        game.game_state = MagicMock()
        game.game_state.level = 2
        game.game_state.turn = 50
        game.game_state.game_over = False
        game.game_state.admin_spawned = False
        game.game_state.dungeon_seed = 12345
        game.game_state.threat_scan_turns = 0
        game.game_state.melee_kills_this_turn = 0
        game.game_state.melee_kills_previous_turn = 0
        game.game_state.speed_boost_kills_this_turn = 0
        game.game_state.player_pending_turn_bonus = 0

        game.game_map = MagicMock()
        game.game_map.tiles = {}
        game.game_map.blind_spots = set()
        game.game_map.used_blind_spots = set()
        game.game_map.cooling_nodes = {}
        game.game_map.cpu_recovery_nodes = {}
        game.game_map.ghost_nodes = {}
        game.game_map.gateway_codes = {}
        game.game_map.gateway_position = None
        game.game_map.exploit_nodes = {}
        game.game_map.data_fragment_nodes = set()
        game.game_map.code_nodes = {}

        game.enemy_manager = MagicMock()
        game.enemy_manager.enemies = []

        return game

    def test_ascension_level_saved_in_data(self, mock_game_engine):
        """Ascension level should be included in save data."""
        from rsp.systems.save import SaveGameManager

        save_data = SaveGameManager.create_save_data(mock_game_engine)

        assert "ascension_level" in save_data
        assert save_data["ascension_level"] == 7

    def test_ascension_level_zero_saved(self, mock_game_engine):
        """A0 should also be saved correctly."""
        from rsp.systems.save import SaveGameManager

        mock_game_engine.ascension_level = 0
        save_data = SaveGameManager.create_save_data(mock_game_engine)

        assert save_data["ascension_level"] == 0

    def test_ascension_level_max_saved(self, mock_game_engine):
        """A20 should be saved correctly."""
        from rsp.systems.save import SaveGameManager

        mock_game_engine.ascension_level = 20
        save_data = SaveGameManager.create_save_data(mock_game_engine)

        assert save_data["ascension_level"] == 20


class TestAscensionLoad:
    """Loading restores the ascension level and rebuilds its modifiers."""

    def _rewrite_save(self, edit):
        path = SaveGameManager._get_save_file_path()
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        edit(data)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def test_load_recalculates_modifiers_from_saved_level(self, basic_game_engine):
        game = basic_game_engine
        assert SaveGameManager.save_game(game)
        self._rewrite_save(lambda d: d.update(ascension_level=7))

        assert GameStatePersistence(game).load_from_save() is True
        assert game.ascension_level == 7
        assert game.ascension_modifiers.hostile_trace_bonus == 0.2  # A7
        assert game.ascension_modifiers.enemy_damage_multiplier == 1.2  # A4

    def test_old_save_without_ascension_fields_loads_at_a0(self, basic_game_engine):
        game = basic_game_engine
        game.ascension_level = 9
        assert SaveGameManager.save_game(game)

        def strip(d):
            del d["ascension_level"]
            del d["map_state"]["used_blind_spots"]
            del d["map_state"]["node_capacity"]

        self._rewrite_save(strip)

        assert GameStatePersistence(game).load_from_save() is True
        assert game.ascension_level == 0
        assert game.ascension_modifiers.enemy_hp_bonus == 0
        assert game.game_map.used_blind_spots == set()


class TestTraceIncreaseWithAscensionModifiers:
    """Test that trace increases correctly with ascension modifiers (A3)."""

    def test_trace_increase_applies_a3_multiplier(self):
        """Trace increase should be multiplied by A3 modifier."""
        from unittest.mock import MagicMock

        from rsp.core.config import GameBalance
        from rsp.core.state import TurnProcessor
        from rsp.systems.ascension import calculate_ascension_modifiers

        # Setup: A3 has 2.0x trace multiplier
        modifiers = calculate_ascension_modifiers(3)
        assert modifiers.trace_gain_multiplier == 2.0

        # Create mock game state
        mock_game_state = MagicMock()
        mock_game_state.turn = GameBalance.TRACE_INCREASE_INTERVAL  # Trigger trace increase
        mock_game_state.get_current_network_config.return_value = {"background_trace": 1}
        mock_message_log = MagicMock()

        # Create turn processor with A3 modifiers
        processor = TurnProcessor(mock_game_state, mock_message_log, modifiers)

        # Create mock player
        mock_player = MagicMock()
        mock_player.trace_level = 0.0

        # Process trace increase
        processor._process_trace_increase(mock_player)

        # Trace should be base * A3 multiplier = 1 * 1.0 * 2.0 = 2.0
        expected_trace = 1 * GameBalance.TRACE_INCREASE_AMOUNT * 2.0
        assert mock_player.trace_level == expected_trace

    def test_trace_increase_only_happens_once_per_interval(self):
        """Trace should only increase once per TRACE_INCREASE_INTERVAL, not twice."""
        from unittest.mock import MagicMock

        from rsp.core.config import GameBalance
        from rsp.core.state import TurnProcessor
        from rsp.systems.ascension import calculate_ascension_modifiers

        # Use A0 (no modifier) for simpler calculation
        modifiers = calculate_ascension_modifiers(0)
        assert modifiers.trace_gain_multiplier == 1.0

        # Create mock game state at trace increase interval
        mock_game_state = MagicMock()
        mock_game_state.turn = GameBalance.TRACE_INCREASE_INTERVAL
        mock_game_state.get_current_network_config.return_value = {"background_trace": 1}
        mock_message_log = MagicMock()

        processor = TurnProcessor(mock_game_state, mock_message_log, modifiers)

        mock_player = MagicMock()
        mock_player.trace_level = 0.0

        # Call _process_trace_increase directly
        processor._process_trace_increase(mock_player)

        # Should be exactly the expected amount (not doubled)
        expected_trace = 1 * GameBalance.TRACE_INCREASE_AMOUNT * 1.0
        assert mock_player.trace_level == expected_trace

        # If we had the bug, trace would be doubled (once from TurnProcessor, once from
        # GameTurnManager) but since we fixed it, only TurnProcessor handles trace

    def test_no_trace_increase_before_interval(self):
        """Trace should not increase before reaching the interval."""
        from unittest.mock import MagicMock

        from rsp.core.config import GameBalance
        from rsp.core.state import TurnProcessor
        from rsp.systems.ascension import calculate_ascension_modifiers

        modifiers = calculate_ascension_modifiers(0)

        # Set turn to 1 less than the interval
        mock_game_state = MagicMock()
        mock_game_state.turn = GameBalance.TRACE_INCREASE_INTERVAL - 1
        mock_message_log = MagicMock()

        processor = TurnProcessor(mock_game_state, mock_message_log, modifiers)

        mock_player = MagicMock()
        mock_player.trace_level = 10.0

        # Process trace increase
        processor._process_trace_increase(mock_player)

        # Trace should NOT have changed
        assert mock_player.trace_level == 10.0
