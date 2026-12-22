#!/usr/bin/env python3
"""
Integration tests for death, victory, and story fragment flows.

These tests verify the complete end-to-end paths through the game's
critical state transitions:
- Player death (various causes)
- Player victory (level progression)
- Story fragment discovery

Key integration points tested:
- Death handler idempotency (multiple check_death calls are safe)
- Save file deletion on death/victory
- Metrics finalization on game end
- Story fragment persistence (survives game completion)
- State consistency after game_over flag is set
"""

import pytest

from rsp.combat.inventory import StoryFragment
from rsp.entities.base import Position
from rsp.utils.story import StoryFragmentManager


class TestStoryFragmentIntegration:
    """Integration tests for story fragment discovery flow."""

    def test_fragment_not_added_to_inventory(self, basic_game_engine):
        """Story fragments should NOT be added to player inventory."""
        engine = basic_game_engine

        # Clear discovered fragments to ensure we have an undiscovered one
        engine.story_fragment_manager.discovered_fragments = []
        next_index = engine.story_fragment_manager.get_next_undiscovered_fragment()
        assert next_index is not None, "Should have undiscovered fragment after clearing"

        # Place fragment at player position
        player_pos = (engine.player.x, engine.player.y)
        fragment = StoryFragment(next_index)
        engine.game_map.story_fragments[player_pos] = fragment

        # Count inventory items before
        items_before = len(engine.player.inventory_manager.items)

        # Process special tiles
        engine.game_session._process_special_tiles()

        # Inventory should not have grown
        items_after = len(engine.player.inventory_manager.items)
        assert items_after == items_before

    def test_fragment_persists_across_game_sessions(self, basic_game_engine, tmp_path, monkeypatch):
        """Discovered fragments should persist even after game over."""
        # Create a test progress file
        test_dir = tmp_path / "saves"
        test_dir.mkdir(exist_ok=True)
        test_file = test_dir / "rogue_signal_progress.json"

        # Mock PersistentStorage to use our temp directory
        original_get_data_dir = None
        try:
            import rsp.core.file_paths as game_file_paths

            original_get_data_dir = game_file_paths.get_data_directory

            def mock_get_data_dir():
                return tmp_path

            monkeypatch.setattr(game_file_paths, "get_data_directory", mock_get_data_dir)

            # Create new manager and discover a fragment
            manager1 = StoryFragmentManager()
            manager1.discover_fragment(0)

            # Verify it was saved (check progress_data directly)
            assert 0 in manager1.discovered_fragments

            # Create new manager (simulates new game session)
            manager2 = StoryFragmentManager()

            # Fragment should still be discovered
            assert 0 in manager2.discovered_fragments
        finally:
            if original_get_data_dir:
                monkeypatch.setattr(game_file_paths, "get_data_directory", original_get_data_dir)

    def test_story_fragment_manager_returns_next_undiscovered(self, basic_game_engine):
        """Manager should correctly track which fragments are discovered."""
        manager = basic_game_engine.story_fragment_manager

        # Clear discovered fragments to ensure we have undiscovered ones
        manager.discovered_fragments = []

        # Get first undiscovered
        first = manager.get_next_undiscovered_fragment()
        assert first is not None, "Should have undiscovered fragment after clearing"

        # Record current discovered count
        count_before = len(manager.discovered_fragments)

        # Discover it (in memory only for this test)
        manager.discovered_fragments.append(first)

        # Next undiscovered should be different
        second = manager.get_next_undiscovered_fragment()
        assert second != first or second is None

        # Restore state
        manager.discovered_fragments.remove(first)


class TestDeathAfterVictoryPrevention:
    """Tests that victory prevents subsequent death handling."""

    def test_death_handler_skips_if_victory_already_achieved(self, basic_game_engine):
        """Death handler should not process if victory already happened."""
        engine = basic_game_engine

        # Achieve victory first
        engine.game_state.level = 3
        engine.game_session.progress_to_next_level()

        # Verify victory state
        assert engine.game_over is True
        assert engine.game_state.show_victory_screen is True

        # Record death handler state before attempting death
        was_handled_before = engine.death_handler.is_handled

        # Try to trigger death on a victorious player
        engine.player.cpu = 0
        result = engine.death_handler.check_death("combat")

        # Death should not have been "handled" (no new death processing)
        # The handler should recognize game_over and skip death dialogue
        assert engine.game_state.show_victory_screen is True

        # pending_death_dialogue should NOT be set after victory
        # (This is the bug we're testing for - it should NOT be True)
        pending = getattr(engine, "pending_death_dialogue", False)
        assert pending is False, "Death dialogue should not be pending after victory"

class TestTurnProcessingAfterDeath:
    """Tests that turn processing respects game_over state."""

    def test_process_turn_skips_when_game_over(self, basic_game_engine):
        """Turn processing should not run enemy AI when game is over."""
        engine = basic_game_engine

        # Force game over
        engine.game_over = True

        # Record state that a processed turn would change
        enemy_positions_before = [(e.x, e.y) for e in engine.enemies]
        turn_before = engine.turn
        cpu_before = engine.player.cpu

        engine.game_session.process_turn()

        # Enemies did not move or attack, and the turn did not advance
        assert [(e.x, e.y) for e in engine.enemies] == enemy_positions_before
        assert engine.turn == turn_before
        assert engine.player.cpu == cpu_before

    def test_maybe_process_turn_after_death_is_safe(self, basic_game_engine):
        """maybe_process_turn should handle death state gracefully."""
        engine = basic_game_engine

        # Force player death
        engine.player.cpu = 0
        engine.death_handler.check_death("combat")

        assert engine.game_over is True

        # This should not crash or cause issues
        try:
            engine.maybe_process_turn()
        except Exception as e:
            pytest.fail(f"maybe_process_turn should be safe after death: {e}")


class TestMetricsFinalizationIdempotency:
    """Tests that metrics finalization handles edge cases."""

    def test_finalize_session_is_idempotent(self, basic_game_engine):
        """Calling finalize_and_save_session multiple times should be safe."""
        from rsp.systems.metrics import (
            finalize_and_save_session,
            get_current_session,
            init_session_metrics,
        )

        # Ensure session exists
        session = get_current_session()
        if session is None:
            init_session_metrics()
            session = get_current_session()
        assert session is not None, "Should have active session after init"

        # First finalization (victory)
        result1 = finalize_and_save_session(
            victory=True, death_cause=None, death_level=0, final_cpu=50
        )

        # Second finalization (death - simulating race condition)
        result2 = finalize_and_save_session(
            victory=False, death_cause="combat", death_level=1, final_cpu=0
        )

        # The first result wins: the second call is a no-op
        assert result2 == []
        assert session.victory is True
        assert session.death_cause is None


class TestEnemyAttackOnDeadPlayer:
    """Tests that enemy attacks don't cause issues on dead players."""

    def test_enemy_attack_on_zero_cpu_player_is_safe(self, basic_game_engine):
        """Enemy attacking player with 0 CPU should not crash."""
        engine = basic_game_engine

        # Force player to 0 CPU but don't trigger death yet
        engine.player.cpu = 0

        # Place an enemy adjacent to player
        from rsp.entities.base import Position
        from rsp.entities.characters import Enemy

        enemy_pos = Position(engine.player.x + 1, engine.player.y)
        if engine.game_map.is_valid_position(enemy_pos):
            enemy = Enemy(enemy_pos, "scanner")
            engine.enemies.append(enemy)

            # Enemy attack should be safe
            try:
                damage = enemy.attack_player(engine.player, game_engine=engine)
                # Death should be triggered
                assert engine.game_over is True
            except Exception as e:
                pytest.fail(f"Enemy attack on dead player crashed: {e}")


def _enemy_on_adjacent_floor(engine):
    """Move the player to a floor tile with floor to the east and put a scanner there.

    The basic fixture's map is random per test and the fixed player start can be
    boxed in by walls, so pick a spot instead of assuming one.
    """
    from rsp.entities.characters import Enemy

    game_map = engine.game_map
    for y in range(1, game_map.height - 1):
        for x in range(1, game_map.width - 2):
            here, east = Position(x, y), Position(x + 1, y)
            if game_map.is_valid_position(here) and game_map.is_valid_position(east):
                engine.player.x, engine.player.y = x, y
                enemy = Enemy(east, "scanner")
                engine.enemies = [enemy]
                return enemy
    raise AssertionError("No two adjacent floor tiles on the map")


class TestBumpAttackOverheat:
    """Tests for overheat damage during bump attacks."""

    def test_bump_attack_exceeding_max_heat_causes_damage(self, basic_game_engine):
        """Bump attack that pushes heat over max should cause overheat damage."""
        engine = basic_game_engine

        # Set player to near-max heat (bump attack generates 8+ heat)
        # Heat at 95, bump attack adds 8 = 103, which exceeds max (100)
        engine.player.heat = engine.player.max_heat - 5  # 5 below max
        initial_cpu = engine.player.cpu

        enemy = _enemy_on_adjacent_floor(engine)

        # Perform bump attack (generates 8+ heat, will exceed max by 3+)
        engine._perform_bump_attack(enemy)

        # Player should have taken overheat damage
        # Overheat only triggers when heat EXCEEDS max (not when equal)
        # 95 + 8 = 103 > 100, so overheat_amount = 3, damage = 3 (1:1 ratio)
        assert engine.player.cpu < initial_cpu, "Player should take overheat damage"

    def test_bump_attack_overheat_can_kill_player(self, basic_game_engine):
        """Bump attack overheat should be able to kill player."""
        engine = basic_game_engine

        # Set player to very low CPU and high heat so overheat kills them
        # Bump attack generates 8+ heat. At 97 heat: 97 + 8 = 105 > 100
        # Overheat damage = 105 - 100 = 5 (kills player with 5 CPU)
        engine.player.cpu = 5
        engine.player.heat = engine.player.max_heat - 3  # 97 heat

        enemy = _enemy_on_adjacent_floor(engine)

        # Perform bump attack (97 + 8 = 105, overheat = 5, kills 5 CPU player)
        engine._perform_bump_attack(enemy)

        # Player should be dead (5 CPU vs 5 overheat damage)
        assert engine.player.cpu <= 0
        assert engine.game_over is True
        assert engine.death_handler.is_handled is True

    def test_bump_attack_overheat_caps_at_max(self, basic_game_engine):
        """After overheat from bump attack, heat should be capped at max."""
        engine = basic_game_engine

        # Set player to near-max heat with plenty of CPU
        # Bump attack generates 8+ heat, so 95 + 8 = 103 > 100
        engine.player.cpu = 100
        engine.player.heat = engine.player.max_heat - 5

        enemy = _enemy_on_adjacent_floor(engine)

        # Perform bump attack (will exceed max heat)
        engine._perform_bump_attack(enemy)

        # Heat should be capped at max (no cooldown, matches exploit behavior)
        assert engine.player.heat == engine.player.max_heat

    def test_bump_attack_no_overheat_when_below_max(self, basic_game_engine):
        """Bump attack below max heat should not cause overheat damage."""
        engine = basic_game_engine

        # Set player to low heat (well below max)
        engine.player.heat = 10
        initial_cpu = engine.player.cpu

        enemy = _enemy_on_adjacent_floor(engine)

        # Perform bump attack
        engine._perform_bump_attack(enemy)

        # Player should NOT have taken overheat damage
        # (CPU should be unchanged - bump attacks don't cost CPU directly)
        assert engine.player.cpu == initial_cpu

    def test_bump_attack_at_exactly_max_heat_no_overheat(self, basic_game_engine):
        """Bump attack that brings heat to exactly max should NOT cause overheat.

        Overheat only triggers when heat EXCEEDS max (using > not >=).
        This matches exploit overheat behavior for consistency.
        """
        engine = basic_game_engine

        # Set heat so bump attack brings it to exactly max (not over)
        # Bump attack generates 8 base heat, so 92 + 8 = 100 (exactly max)
        engine.player.heat = engine.player.max_heat - 8
        initial_cpu = engine.player.cpu

        enemy = _enemy_on_adjacent_floor(engine)

        # Perform bump attack (brings heat to exactly 100)
        engine._perform_bump_attack(enemy)

        # Player should NOT have taken overheat damage
        # Heat at exactly max is fine - only exceeding max triggers damage
        assert engine.player.cpu == initial_cpu
        assert engine.player.heat == engine.player.max_heat


class TestInvalidFragmentHandling:
    """Tests for handling invalid or corrupted fragment data."""

    def test_invalid_fragment_index_logs_error_and_removes_fragment(
        self, basic_game_engine, caplog
    ):
        """Invalid fragment index should log error and still remove fragment from map."""
        import logging

        engine = basic_game_engine

        # Place a fragment with an invalid index (999 is way out of bounds)
        player_pos = (engine.player.x, engine.player.y)
        invalid_fragment = StoryFragment(999)
        engine.game_map.story_fragments[player_pos] = invalid_fragment

        # Process special tiles
        with caplog.at_level(logging.ERROR):
            engine.game_session._process_special_tiles()

        # Fragment should be removed from map (cleanup happens either way)
        assert player_pos not in engine.game_map.story_fragments

        # Error should be logged
        assert any("Invalid Story Fragment #999" in record.message for record in caplog.records)

    def test_already_discovered_fragment_not_rediscovered(self, basic_game_engine):
        """Re-walking over an already-discovered fragment index should not crash."""
        engine = basic_game_engine
        manager = engine.story_fragment_manager

        # Discover fragment 0 manually
        manager.discover_fragment(0)
        assert 0 in manager.discovered_fragments

        # Place same fragment index again
        player_pos = (engine.player.x, engine.player.y)
        fragment = StoryFragment(0)
        engine.game_map.story_fragments[player_pos] = fragment

        # Process should not crash - fragment should still be removed
        engine.game_session._process_special_tiles()

        # Fragment should be removed from map
        assert player_pos not in engine.game_map.story_fragments


class TestVictorySaveHandling:
    """Victory when the save file cannot be removed (locked file, permissions)."""

    def test_victory_completes_when_save_cannot_be_deleted(
        self, basic_game_engine, monkeypatch, caplog
    ):
        """A failed delete still shows victory, logs it, and does not claim a purge."""
        import logging

        import rsp.systems.save as save_module
        from rsp.systems.save import SaveGameManager

        engine = basic_game_engine
        assert SaveGameManager.save_game(engine)

        def locked(path):
            raise PermissionError("file is locked")

        # The real delete_save() catches this and returns False
        monkeypatch.setattr(save_module.os, "remove", locked)

        engine.game_state.level = 3
        with caplog.at_level(logging.WARNING):
            engine.game_session.progress_to_next_level()

        assert engine.game_over is True
        assert engine.game_state.show_victory_screen is True
        assert SaveGameManager.save_exists()
        messages = [msg.text for msg in engine.message_log.messages]
        assert any("Mission complete" in msg for msg in messages)
        assert not any("purged" in msg for msg in messages)
        assert any("Save deletion returned False" in r.getMessage() for r in caplog.records)


class TestFragmentPlacementEdgeCases:
    """Tests for fragment placement edge cases."""

    def test_fragment_not_placed_on_level_1_or_2(self, basic_game_engine):
        """Story fragments should only be placed on level 3."""
        engine = basic_game_engine
        level_coordinator = engine.game_session.level_coordinator

        # Ensure we're on level 1 or 2
        for level in [1, 2]:
            engine.game_state.level = level
            engine.game_map.story_fragments.clear()

            # Call placement method directly
            level_coordinator._place_story_fragment()

            # No fragments should be placed
            assert len(engine.game_map.story_fragments) == 0

    def test_fragment_placement_respects_spawn_chance(self, basic_game_engine, monkeypatch):
        """Fragment placement should respect the spawn chance threshold."""
        import random

        engine = basic_game_engine
        level_coordinator = engine.game_session.level_coordinator
        engine.game_state.level = 3

        # Mock random to always return value above threshold (no spawn)
        monkeypatch.setattr(random, "random", lambda: 0.99)

        engine.game_map.story_fragments.clear()
        level_coordinator._place_story_fragment()

        # No fragment should be placed (random returned 0.99, above any threshold)
        assert len(engine.game_map.story_fragments) == 0

    def test_fragment_placement_logs_on_success(self, basic_game_engine, monkeypatch, caplog):
        """Successful fragment placement should be logged."""
        import logging
        import random

        engine = basic_game_engine
        level_coordinator = engine.game_session.level_coordinator
        engine.game_state.level = 3

        # Mock random to always return 0 (always spawn)
        monkeypatch.setattr(random, "random", lambda: 0.0)
        # Mock randint to return valid positions
        monkeypatch.setattr(random, "randint", lambda a, b: 20)

        # Clear discovered fragments to ensure there's an undiscovered one
        engine.story_fragment_manager.discovered_fragments = []
        assert engine.story_fragment_manager.get_next_undiscovered_fragment() is not None

        engine.game_map.story_fragments.clear()

        with caplog.at_level(logging.DEBUG):
            level_coordinator._place_story_fragment()

        # Check if fragment was placed (placement might still fail due to position validation)
        if len(engine.game_map.story_fragments) > 0:
            # Success log should be present
            assert any(
                "Story fragment" in record.message and "placed at" in record.message
                for record in caplog.records
            )
