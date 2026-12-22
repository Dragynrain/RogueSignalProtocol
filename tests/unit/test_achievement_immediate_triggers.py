"""
Unit tests for achievement immediate trigger timing.

These tests verify that achievements trigger IMMEDIATELY when their conditions are met,
not delayed until the next unrelated event (like enemy kills).

Bug context: system_restore achievement was only triggering after killing an enemy,
even though the restoration node was used earlier. This is because track() only
increments metrics but doesn't check achievements - only track_enemy_killed() did.
"""

from unittest.mock import MagicMock, patch

import pytest

import rsp.systems.metrics as game_metrics
from rsp.systems.achievements import AchievementManager
from rsp.systems.metrics import get_current_session, init_session_metrics, track


class TestImmediateAchievementTrigger:
    """track(..., game=...) checks achievements right away; without a game it does not."""

    @pytest.fixture(autouse=True)
    def setup_session(self):
        init_session_metrics()
        yield
        game_metrics._current_session = None

    def test_track_with_game_checks_achievements_immediately(self):
        session = get_current_session()
        game = MagicMock()

        with patch.object(AchievementManager, "check_immediate_achievements_and_notify") as check:
            track("restoration_nodes_used", game=game)

        assert session.restoration_nodes_used == 1
        check.assert_called_once_with(session, game)

    def test_track_without_game_does_not_check(self):
        session = get_current_session()

        with patch.object(AchievementManager, "check_immediate_achievements_and_notify") as check:
            track("restoration_nodes_used")

        assert session.restoration_nodes_used == 1
        check.assert_not_called()
