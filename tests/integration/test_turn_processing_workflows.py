"""
Turn Processing Workflow Integration Tests

Tests turn processing through GameEngine.process_turn():
- Turn counter increments, and nothing runs after game over
- Temporary effect duration
- Enemy actions (attack, chase, disabled) and alert state transitions

Exact heat decay is tested in test_heat_edge_cases.py, background trace in
test_trace_level_management.py, and special nodes in
test_resource_management_workflow.py.
"""

from unittest.mock import Mock

import pytest

import rsp.combat.turn_manager as turn_manager_module
from rsp.core.engine import GameEngine
from rsp.entities.base import EnemyState, Position
from rsp.systems.prologue_thoughts import has_shown_thought, reset_prologue_thoughts
from tests.fixtures.quick_fixtures import silent_settings
from tests.fixtures.simple_fixtures import enemy_builder


class TestBasicTurnProcessing:
    """Test fundamental turn processing mechanics."""

    def test_turn_counter_increments(self, basic_game_engine):
        """Test turn counter increments each turn."""

        initial_turn = basic_game_engine.turn

        # Process turn
        basic_game_engine.process_turn()

        # Verify turn incremented
        assert basic_game_engine.turn == initial_turn + 1, "Turn counter should increment"

    def test_multiple_turns_increment_correctly(self, basic_game_engine):
        """Test turn counter increments correctly over multiple turns."""

        initial_turn = basic_game_engine.turn

        # Process 10 turns
        for i in range(10):
            basic_game_engine.process_turn()

        # Verify turn incremented by 10
        assert basic_game_engine.turn == initial_turn + 10, "Turn should increment by 10"


class TestTemporaryEffectDuration:
    """Test temporary effect duration decrements per turn."""

    def test_temporary_effect_decrements_each_turn(self, basic_game_engine):
        """Test temporary effect duration decrements each turn."""

        # Apply temporary effect
        basic_game_engine.player.temporary_effects["speed_boost_turns"] = 5

        # Process turn
        basic_game_engine.process_turn()

        # Verify effect decremented
        assert (
            basic_game_engine.player.temporary_effects["speed_boost_turns"] == 4
        ), "Effect duration should decrement"

    def test_temporary_effect_expires_after_duration(self, basic_game_engine):
        """Test temporary effect expires after duration reaches 0."""

        # Apply temporary effect with short duration
        basic_game_engine.player.temporary_effects["traffic_masquerade_turns"] = 2

        # Process 3 turns
        for _ in range(3):
            basic_game_engine.process_turn()

        # Verify effect expired
        assert (
            basic_game_engine.player.temporary_effects.get("traffic_masquerade_turns", 0) == 0
        ), "Effect should expire"

    def test_multiple_temporary_effects_tracked_separately(self, basic_game_engine):
        """Test multiple temporary effects are tracked and decremented separately."""

        # Clear enemies to avoid inhibitor attacks interfering with test
        basic_game_engine.enemies = []

        # Apply multiple effects
        basic_game_engine.player.temporary_effects["speed_boost_turns"] = 5
        basic_game_engine.player.temporary_effects["enhanced_vision_turns"] = 3
        basic_game_engine.player.temporary_effects["traffic_masquerade_turns"] = 2

        # Process 2 turns
        for _ in range(2):
            basic_game_engine.process_turn()

        # Verify each effect decremented independently
        assert basic_game_engine.player.temporary_effects["speed_boost_turns"] == 3
        assert basic_game_engine.player.temporary_effects["enhanced_vision_turns"] == 1
        assert (
            basic_game_engine.player.temporary_effects.get("traffic_masquerade_turns", 0) == 0
        )  # Should be expired


class TestEnemyTurnProcessing:
    """Test enemy processing during turn workflow."""

    def test_hostile_enemy_attacks_adjacent_player(self, basic_game_engine):
        """An adjacent hostile enemy attacks the player during turn processing."""

        # Position player and ensure no shadows interfere with visibility
        player_pos = Position(20, 20)
        basic_game_engine.player.position = player_pos
        basic_game_engine.game_map.blind_spots.discard((player_pos.x, player_pos.y))
        basic_game_engine.game_map.ghost_nodes.pop((player_pos.x, player_pos.y), None)

        # Adjacent enemy can always see the player, so it stays hostile
        enemy_pos = Position(21, 20)
        basic_game_engine.game_map.blind_spots.discard((enemy_pos.x, enemy_pos.y))
        basic_game_engine.game_map.ghost_nodes.pop((enemy_pos.x, enemy_pos.y), None)

        enemy = enemy_builder(
            "bot",
            pos=(enemy_pos.x, enemy_pos.y),
            state=EnemyState.HOSTILE,
            last_seen=(player_pos.x, player_pos.y),
        )
        basic_game_engine.enemies = [enemy]
        initial_cpu = basic_game_engine.player.cpu

        for _ in range(5):
            basic_game_engine.process_turn()

        assert enemy.state == EnemyState.HOSTILE, f"Enemy should stay hostile, not {enemy.state}"
        assert basic_game_engine.player.cpu < initial_cpu, "Adjacent hostile enemy should attack"

    def test_hostile_enemy_moves_toward_player(self, basic_game_engine):
        """A hostile enemy in sight steps toward the player during turn processing."""
        game_map = basic_game_engine.game_map

        # Find three open floor tiles in a row from the generated map. Removing walls
        # after generation would not update the FOV transparency map.
        row = None
        for y in range(1, game_map.height - 1):
            for x in range(1, game_map.width - 3):
                tiles = [(x, y), (x + 1, y), (x + 2, y)]
                if all(
                    t not in game_map.walls
                    and t not in game_map.blind_spots
                    and t not in game_map.ghost_nodes
                    for t in tiles
                ):
                    row = tiles
                    break
            if row:
                break
        assert row is not None, "Map has no open 3-tile row"

        basic_game_engine.player.position = Position(*row[0])
        enemy = enemy_builder("bot", pos=row[2], state=EnemyState.HOSTILE, last_seen=row[0])
        basic_game_engine.enemies = [enemy]
        start_distance = enemy.position.grid_distance_to(basic_game_engine.player.position)

        basic_game_engine.process_turn()

        assert start_distance == 2
        assert (
            enemy.position.grid_distance_to(basic_game_engine.player.position) == 1
        ), "Hostile enemy should close the gap by one tile"

    def test_disabled_enemy_skips_turn(self, basic_game_engine):
        """Test disabled enemy does not act during turn."""

        # Create disabled enemy
        enemy = enemy_builder("bot", pos=(15, 15))
        enemy.state = EnemyState.HOSTILE
        enemy.disabled_turns = 3
        basic_game_engine.enemies = [enemy]

        initial_x = enemy.x
        initial_y = enemy.y

        # Process turn
        basic_game_engine.process_turn()

        # Verify disabled enemy didn't move
        assert enemy.x == initial_x and enemy.y == initial_y, "Disabled enemy should not move"

        # Verify disabled counter decremented
        assert enemy.disabled_turns == 2, "Disabled turns should decrement"


class TestTurnProcessingEdgeCases:
    """Test edge cases in turn processing."""

    def test_turn_processing_with_no_enemies(self, basic_game_engine):
        """Test turn processing works correctly with no enemies."""

        # Remove all enemies
        basic_game_engine.enemies = []

        initial_turn = basic_game_engine.turn

        # Process turn
        basic_game_engine.process_turn()

        # Verify turn still processed
        assert (
            basic_game_engine.turn == initial_turn + 1
        ), "Turn should process even without enemies"

    def test_turn_processing_while_game_over(self, basic_game_engine):
        """Test turn processing behavior when game is over."""

        # Set game over
        basic_game_engine.game_over = True

        initial_turn = basic_game_engine.turn
        initial_enemy_positions = [(e.x, e.y) for e in basic_game_engine.enemies]

        # Try to process turn
        basic_game_engine.process_turn()

        # Turn processing is skipped entirely once the game is over
        assert basic_game_engine.game_over, "Game over state should persist"
        assert basic_game_engine.turn == initial_turn, "Turn should not advance after game over"
        assert [
            (e.x, e.y) for e in basic_game_engine.enemies
        ] == initial_enemy_positions, "Enemies should not act after game over"

    def test_massive_turn_count_does_not_overflow(self, basic_game_engine):
        """Test turn counter handles large numbers correctly."""

        # Set turn to large number
        basic_game_engine.turn = 9999

        # Process turn
        basic_game_engine.process_turn()

        # Verify turn incremented correctly
        assert basic_game_engine.turn == 10000, "Turn counter should handle large numbers"


class TestAlertStateTransitions:
    """Test enemy alert state machine transitions during turn processing."""

    def test_unaware_to_alert_transition(self, basic_game_engine):
        """Test enemy transitions from UNAWARE to ALERT when spotting player."""
        # Place enemy where it can see player
        enemy = enemy_builder("hunter", pos=(5, 5))
        enemy.state = EnemyState.UNAWARE
        enemy.vision = 10  # Ensure can see player
        basic_game_engine.enemies = [enemy]

        # Place player in enemy's line of sight
        basic_game_engine.player.x = 6
        basic_game_engine.player.y = 5

        # Process turn
        basic_game_engine.process_turn()

        # Enemy should have detected player (either ALERT or HOSTILE)
        assert enemy.state != EnemyState.UNAWARE, "Enemy should detect player"

    def test_alert_enemy_becomes_hostile(self, basic_game_engine):
        """Test alert enemy becomes hostile when timer expires while seeing player."""
        enemy = enemy_builder("hunter", pos=(5, 5))
        enemy.state = EnemyState.ALERT
        enemy.alert_timer = 1  # Will hit 0 this turn
        enemy.vision = 10
        enemy.last_seen_player = Position(6, 5)
        basic_game_engine.enemies = [enemy]

        # Place player in enemy's line of sight
        basic_game_engine.player.x = 6
        basic_game_engine.player.y = 5

        # Process turn
        basic_game_engine.process_turn()

        # Enemy should become hostile
        assert enemy.state == EnemyState.HOSTILE, "Alert enemy should become hostile"

    def test_alert_enemy_loses_interest_when_player_hides(self, basic_game_engine):
        """Test alert enemy returns to unaware when losing sight of player."""
        enemy = enemy_builder("scanner", pos=(5, 5))
        enemy.state = EnemyState.ALERT
        enemy.alert_timer = 1
        enemy.vision = 5
        enemy.last_seen_player = Position(6, 5)
        basic_game_engine.enemies = [enemy]

        # Place player far away (out of vision range)
        basic_game_engine.player.x = 40
        basic_game_engine.player.y = 40

        # Process turn
        basic_game_engine.process_turn()

        # Enemy should return to unaware
        assert enemy.state == EnemyState.UNAWARE, "Enemy should lose interest"

    def test_state_change_clears_movement_queue(self, basic_game_engine):
        """Test enemy movement queue is cleared on state change."""
        enemy = enemy_builder("patrol", pos=(10, 10))
        enemy.state = EnemyState.UNAWARE
        enemy.vision = 10
        enemy.move_queue = [Position(11, 10), Position(12, 10), Position(13, 10)]
        basic_game_engine.enemies = [enemy]

        # Place player to trigger detection
        basic_game_engine.player.x = 11
        basic_game_engine.player.y = 10

        # Process turn
        basic_game_engine.process_turn()

        assert enemy.state == EnemyState.ALERT, "Adjacent enemy should spot the player"
        assert len(enemy.move_queue) == 0, "Movement queue should clear on state change"


class TestVirusEffectTurnProcessing:
    """Test virus damage is applied correctly each turn."""

    def test_virus_expires_naturally(self, basic_game_engine):
        """Test virus effect expires after duration."""
        basic_game_engine.player.temporary_effects["virus_turns"] = 1

        # Process turn
        basic_game_engine.process_turn()

        # Virus should expire
        assert basic_game_engine.player.temporary_effects["virus_turns"] == 0, "Virus should expire"


class TestMultipleSystemsTurnIntegration:
    """Test turn processing integrates multiple systems correctly."""

    def test_enemy_out_of_vision_range_stays_unaware(self, basic_game_engine):
        """Test enemy out of vision range cannot detect player."""
        # Create enemy with limited vision
        enemy = enemy_builder("scanner", pos=(5, 5))
        enemy.state = EnemyState.UNAWARE
        basic_game_engine.enemies = [enemy]

        # Place player far outside enemy's vision range (scanner has vision ~6)
        basic_game_engine.player.x = 30
        basic_game_engine.player.y = 30

        # Process turn
        basic_game_engine.process_turn()

        # Enemy should stay unaware - player is out of range
        assert enemy.state == EnemyState.UNAWARE, "Enemy should not detect distant player"


class TestTurnWarningsAndNarrative:
    """Warnings and narrative lines that turn processing adds to the message log."""

    def test_crossing_75_trace_warns_and_plays_sound(self, basic_game_engine):
        engine = basic_game_engine
        engine.player.trace_level = 74.9  # config adds a small amount per call
        engine.sound_manager.play_sound = Mock()
        turn_manager = engine.game_session.turn_manager

        turn_manager._increase_trace(2, "trace_continuous_hostile")

        texts = [m.text for m in engine.message_log.messages]
        assert engine.player.trace_level >= 75
        assert "WARNING: High trace level!" in texts
        engine.sound_manager.play_sound.assert_any_call("trace_threshold")
        high_trace_lines = engine.narrative_manager.messages["high_trace"]
        assert any(t in high_trace_lines for t in texts), texts

    def test_low_cpu_adds_narrative_line(self, basic_game_engine, monkeypatch):
        engine = basic_game_engine
        engine.enemies = []
        engine.player.cpu = int(engine.player.max_cpu * 0.2)
        monkeypatch.setattr(turn_manager_module.random, "random", lambda: 0.0)
        before = len(engine.message_log.messages)

        engine.process_turn()

        new_texts = [m.text for m in engine.message_log.messages[before:]]
        low_cpu_lines = engine.narrative_manager.messages["low_cpu"]
        assert any(t in low_cpu_lines for t in new_texts), new_texts

    def test_prologue_alert_escape_shows_thought(self):
        reset_prologue_thoughts()
        engine = GameEngine(
            settings=silent_settings(), prologue_mode=True, load_save=False, headless=True
        )
        engine.dialogue_state.close_and_clear_queue()
        enemy = enemy_builder("scanner", pos=(25, 20))
        enemy.state = EnemyState.ALERT
        enemy.alert_timer = 1
        enemy.vision = 1
        enemy.last_seen_player = Position(24, 20)
        engine.enemies = [enemy]

        engine.process_turn()

        assert enemy.state == EnemyState.UNAWARE
        assert has_shown_thought("alert_escape_success")
        reset_prologue_thoughts()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
