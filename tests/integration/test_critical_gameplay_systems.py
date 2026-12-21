"""
Critical gameplay systems integration tests.

Most system checks that used to live here only checked that attributes
exist; real behavior is tested in the dedicated files (combat, exploits,
trace level, save/load, death). This file keeps the turn-processing check.
"""


class TestGameStateIntegration:
    """Test critical game state management integration."""

    def test_turn_processing_system_integration(self, basic_game_engine):
        """Processing a turn advances the turn counter."""
        initial_turn = basic_game_engine.turn

        basic_game_engine.process_turn()

        assert basic_game_engine.turn == initial_turn + 1
