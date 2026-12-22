"""
Regression test for virus death save deletion bug.

Bug: When player died from virus damage, save file was not properly deleted
because game_over flag was not set, allowing auto-save on window close to
restore the dead game state.

Death flag, death cause and save deletion for virus and combat deaths are
covered by
tests/integration/test_death_handling_consistency.py::TestDeathHandlingConsistency::test_real_death_deletes_save_and_records_cause.
This file keeps the window-close half of the bug: auto-save after a virus
death must not write a new save.
"""

from rsp.systems.save import SaveGameManager
from tests.test_agent import GameTestAgent


class TestVirusDeathSaveDeletion:
    """Regression tests for virus death save deletion."""

    def test_auto_save_blocked_after_virus_death(self):
        """Auto-save (window close) must not bring back a save after virus death."""
        agent = GameTestAgent(seed=42)

        # Start from a known state: a save exists on disk
        assert SaveGameManager.save_game(agent.engine)
        assert SaveGameManager.save_exists(), "Save should exist before death"

        # Lethal virus damage on the next turn
        agent.engine.player.temporary_effects["virus_turns"] = 5
        agent.engine.player.cpu = 1
        agent.engine.process_turn()

        assert agent.engine.player.cpu <= 0
        assert agent.engine.game_over is True
        assert not SaveGameManager.save_exists(), "Virus death should delete the save"

        # Simulate the window close auto-save
        agent.engine.auto_save()

        assert not SaveGameManager.save_exists(), "Auto-save must be blocked when game_over=True"
