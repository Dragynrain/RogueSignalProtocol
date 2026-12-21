"""
Unit tests for PlayerDeathHandler (src/rsp/systems/death.py).

Death deletes the save with no prompt. These tests use a real save file on
disk (the per-worker isolated data directory from conftest).
"""

import logging

import pytest

from rsp.systems.save import SaveGameManager

# Deaths unlock achievements and queue popups; reset so they do not leak
pytestmark = pytest.mark.usefixtures("clean_achievement_state")


def _kill(engine, cause="combat", source=None):
    engine.player.cpu = 0
    return engine.death_handler.check_death(cause, source=source)


class TestDeathSaveDeletionFailure:
    """Death when the save file cannot be removed (locked file, permissions)."""

    def test_failed_delete_still_ends_game_and_does_not_claim_purge(
        self, basic_game_engine, monkeypatch, caplog
    ):
        engine = basic_game_engine
        assert SaveGameManager.save_game(engine)
        assert SaveGameManager.save_exists()

        import rsp.systems.save as save_module

        def locked(path):
            raise PermissionError("file is locked")

        monkeypatch.setattr(save_module.os, "remove", locked)

        with caplog.at_level(logging.ERROR):
            assert _kill(engine) is True

        # Death itself still completes
        assert engine.game_over is True
        assert engine.pending_death_dialogue is True
        # The save really is still there, so the game must not say it was purged
        assert SaveGameManager.save_exists()
        texts = [m.text for m in engine.message_log.messages]
        assert not any("Save data purged" in t for t in texts)
        # The failure is logged, ASCII only
        errors = [r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR]
        assert any("delete save on death" in msg for msg in errors), errors
        assert all(msg.isascii() for msg in errors)

    def test_successful_delete_reports_purge(self, basic_game_engine):
        engine = basic_game_engine
        assert SaveGameManager.save_game(engine)

        _kill(engine)

        assert not SaveGameManager.save_exists()
        texts = [m.text for m in engine.message_log.messages]
        assert any("Save data purged" in t for t in texts)


class TestDeathHandledOnce:
    """A second check_death after death must not re-run the death steps."""

    def test_second_check_death_does_not_reprocess(self, basic_game_engine, monkeypatch):
        engine = basic_game_engine
        delete_calls = []
        real_delete = SaveGameManager.delete_save.__func__

        def counting_delete(cls):
            delete_calls.append(True)
            return real_delete(cls)

        monkeypatch.setattr(SaveGameManager, "delete_save", classmethod(counting_delete))
        assert SaveGameManager.save_game(engine)

        _kill(engine, "combat", "Scanner")
        first_event = engine.death_handler.death_event
        sound_calls = engine.sound_manager.play_sound.call_count
        # Recreate a save so a re-run would call delete again
        engine.game_over = False
        SaveGameManager.save_game(engine)
        engine.game_over = True

        assert engine.death_handler.check_death("virus") is True
        assert engine.death_handler.check_death("overheat") is True

        assert engine.death_handler.death_event is first_event
        assert first_event.cause == "combat"
        assert first_event.source == "Scanner"
        assert engine.sound_manager.play_sound.call_count == sound_calls
        assert len(delete_calls) == 1


class TestPrologueDeathKeepsMainSave:
    """Dying in the prologue (tutorial) must not delete the main-game save."""

    def test_prologue_death_keeps_existing_save(self, basic_game_engine):
        assert SaveGameManager.save_game(basic_game_engine)
        assert SaveGameManager.save_exists()

        from rsp.core.config import GameSettings
        from rsp.core.engine import GameEngine

        settings = GameSettings()
        settings.master_volume = 0.0
        settings.sfx_volume = 0.0
        settings.music_volume = 0.0
        settings.graphics_mode = "glyph"
        prologue = GameEngine(settings=settings, prologue_mode=True, load_save=False)
        prologue.dialogue_state.close()

        _kill(prologue, "combat", "Scanner")

        assert prologue.prologue_restart_pending is True
        assert prologue.game_over is False
        assert SaveGameManager.save_exists(), "Prologue death must not delete the main save"
