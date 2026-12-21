#!/usr/bin/env python3
"""
Integration tests for prologue (tutorial) flow.

Tests the complete prologue lifecycle:
- Starting prologue from menu
- Death/restart cycle (no permadeath)
- Completion returns to menu
- Save blocking in prologue mode
"""


import pytest

from rsp.core.config import GameSettings
from rsp.core.engine import GameEngine
from rsp.entities.base import Position
from rsp.systems.prologue_thoughts import reset_prologue_thoughts


def silent_settings():
    """Create GameSettings with all audio disabled."""
    settings = GameSettings()
    settings.master_volume = 0.0
    settings.sfx_volume = 0.0
    settings.music_volume = 0.0
    settings.graphics_mode = "glyph"
    return settings


@pytest.fixture(scope="module")
def prologue_engine():
    """One prologue engine for the read-only startup checks (building one costs about 2 s)."""
    return GameEngine(
        settings=silent_settings(),
        prologue_mode=True,
        ascension_level=10,  # prologue must force this back to 0
        load_save=False,
    )


class TestPrologueStartup:
    """Test prologue mode initialization (read-only, shared engine)."""

    def test_prologue_mode_flag_set(self, prologue_engine):
        assert prologue_engine.prologue_mode is True

    def test_prologue_starts_at_level_0(self, prologue_engine):
        assert prologue_engine.level == 0

    def test_prologue_has_ascension_0(self, prologue_engine):
        """Prologue forces ascension level 0 even when a higher level is requested."""
        assert prologue_engine.ascension_level == 0

    def test_prologue_uses_fixed_layout(self, prologue_engine):
        """The fixed tutorial layout has blind spots."""
        assert len(prologue_engine.game_map.blind_spots) > 0

    def test_prologue_has_intro_dialogue(self, prologue_engine):
        assert prologue_engine.dialogue_state.is_active()

    def test_prologue_spawn_position(self, prologue_engine):
        assert (prologue_engine.player.position.x, prologue_engine.player.position.y) == (1, 1)


class TestPrologueDeath:
    """Test prologue death handling (no permadeath)."""

    def test_prologue_death_does_not_set_game_over(self):
        """Death in prologue doesn't set game_over flag."""
        engine = GameEngine(settings=silent_settings(), prologue_mode=True, load_save=False)

        # Dismiss intro dialogue
        engine.dialogue_state.close()

        # Kill the player
        engine.player.cpu = 0
        engine.death_handler.check_death("Test death")

        # game_over should NOT be set in prologue
        assert engine.game_state.game_over is False

    def test_prologue_death_sets_restart_pending(self):
        """Death in prologue sets restart pending flag."""
        engine = GameEngine(settings=silent_settings(), prologue_mode=True, load_save=False)

        # Dismiss intro dialogue
        engine.dialogue_state.close()

        # Kill the player
        engine.player.cpu = 0
        engine.death_handler.check_death("Test death")

        assert engine.prologue_restart_pending is True

    def test_prologue_death_shows_dialogue(self):
        """Death in prologue shows death dialogue."""
        engine = GameEngine(settings=silent_settings(), prologue_mode=True, load_save=False)

        # Dismiss intro dialogue
        engine.dialogue_state.close()

        # Kill the player
        engine.player.cpu = 0
        engine.death_handler.check_death("Test death")

        # Death dialogue should be shown
        assert engine.dialogue_state.is_active()
        assert "CONNECTION LOST" in engine.dialogue_state.active_dialogue.title


class TestPrologueCompletion:
    """Test prologue completion (reaching gateway)."""

    def test_prologue_completion_sets_pending_flag(self):
        """Completing prologue sets completion pending flag."""
        engine = GameEngine(settings=silent_settings(), prologue_mode=True, load_save=False)

        # Dismiss intro dialogue
        engine.dialogue_state.close()

        # Manually trigger level completion (simulating gateway reach)
        engine.next_level()

        # Should set completion pending
        assert engine.prologue_completed_pending is True

    def test_prologue_completion_shows_dialogue(self):
        """Completing prologue shows completion dialogue."""
        engine = GameEngine(settings=silent_settings(), prologue_mode=True, load_save=False)

        # Dismiss intro dialogue
        engine.dialogue_state.close()

        # Manually trigger level completion
        engine.next_level()

        # Completion dialogue should be shown
        assert engine.dialogue_state.is_active()
        assert "UPLINK ESTABLISHED" in engine.dialogue_state.active_dialogue.title


class TestPrologueThoughtTriggers:
    """Test prologue thought triggers fire correctly."""

    def setup_method(self):
        """Reset thought tracking before each test."""
        reset_prologue_thoughts()

    def test_diagonal_move_triggers_thought(self):
        """Diagonal movement triggers diagonal_discover thought."""
        engine = GameEngine(settings=silent_settings(), prologue_mode=True, load_save=False)
        engine.dialogue_state.close()

        # Move diagonally
        engine.move_player(1, 1)

        # Check thought was triggered (message log should contain it)
        # Note: Actual thought content depends on narrative_content.json
        from rsp.systems.prologue_thoughts import has_shown_thought

        assert has_shown_thought("diagonal_discover")

    def test_blind_spot_entry_triggers_thought(self):
        """Standing in a blind spot triggers the blindspot_observe thought."""
        from rsp.systems.prologue_thoughts import has_shown_thought

        engine = GameEngine(settings=silent_settings(), prologue_mode=True, load_save=False)
        engine.dialogue_state.close()
        assert not has_shown_thought("blindspot_observe")

        bx, by = next(iter(engine.game_map.blind_spots))
        engine.player.position = Position(bx, by)
        engine._process_special_tiles()

        assert has_shown_thought("blindspot_observe")


class TestPrologueIsolation:
    """Test prologue is isolated from normal game state."""

    def test_prologue_does_not_save(self, prologue_engine):
        """Neither a direct save nor the auto-save writes a file in prologue mode."""
        from rsp.systems.save import SaveGameManager

        SaveGameManager.delete_save()  # the data dir is shared by tests in this worker
        assert SaveGameManager.save_game(prologue_engine) is False
        assert not SaveGameManager.save_exists()
        prologue_engine.auto_save()
        assert not SaveGameManager.save_exists()

    def test_normal_game_not_affected(self, prologue_engine):
        """Starting a normal game after the prologue starts at level 1, not prologue mode."""
        normal_engine = GameEngine(settings=silent_settings(), prologue_mode=False, load_save=False)
        assert normal_engine.prologue_mode is False
        assert normal_engine.level == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
