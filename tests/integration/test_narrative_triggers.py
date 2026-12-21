#!/usr/bin/env python3
"""
Integration tests for narrative trigger points.

Tests that narrative methods (trigger_gateway_approach, trigger_overheating)
are properly called at the right game events.
"""

import pytest

from rsp.entities.base import Position
from rsp.utils.narrative import NarrativeManager


def _messages(category):
    """The configured messages for a category, straight from narrative_content.json."""
    import json

    with open("narrative_content.json", encoding="utf-8") as f:
        return json.load(f)["environmental_messages"][category]


def _logged_text(engine):
    return " | ".join(str(entry) for entry in engine.message_log.messages)


class TestNarrativeTriggers:
    """NarrativeManager message selection."""

    def test_trigger_gateway_approach_returns_configured_message(self):
        msg = NarrativeManager().trigger_gateway_approach()
        assert msg in _messages("gateway_approach")

    def test_trigger_overheating_returns_configured_message(self):
        msg = NarrativeManager().trigger_overheating()
        assert msg in _messages("overheating")

    def test_messages_do_not_repeat_until_pool_exhausted(self):
        """N calls give N distinct messages; call N+1 starts a fresh pass over the pool."""
        manager = NarrativeManager()
        pool = _messages("overheating")

        first_pass = [manager.trigger_overheating() for _ in pool]
        assert sorted(first_pass) == sorted(pool)

        assert manager.trigger_overheating() in pool
        assert len(manager.shown_messages["overheating"]) == 1


class TestOncePerLevelAndEventMessages:
    def test_first_combat_fires_once_per_level(self):
        manager = NarrativeManager()

        assert manager.trigger_first_combat() in _messages("first_combat")
        assert manager.trigger_first_combat() == ""

        manager.reset_level_flags()
        assert manager.trigger_first_combat() in _messages("first_combat")

    @pytest.mark.parametrize(
        "trigger,category",
        [
            ("trigger_stealth_kill", "stealth_kill"),
            ("trigger_enemy_spotted_you", "enemy_spotted_you"),
        ],
    )
    def test_event_message_from_pool(self, trigger, category):
        assert getattr(NarrativeManager(), trigger)() in _messages(category)


class TestGatewayApproachIntegration:
    """Stepping onto the gateway logs a gateway_approach message (engine.move_player)."""

    def test_gateway_approach_triggers_narrative(self, basic_game_engine):
        engine = basic_game_engine
        target = Position(engine.player.x + 1, engine.player.y)
        engine.game_map.walls.discard((target.x, target.y))
        engine.game_map.invalidate_transparency_cache()
        engine.enemies.clear()
        engine.game_map.gateway = target

        engine.move_player(1, 0)

        assert engine.player.position == target
        assert any(m in _logged_text(engine) for m in _messages("gateway_approach"))


class TestOverheatNarrativeIntegration:
    """An exploit that pushes heat over max logs an overheating message."""

    def test_overheat_triggers_narrative(self, basic_game_engine):
        engine = basic_game_engine
        engine.player.heat = engine.player.max_heat - 1  # the scan cost pushes it over max
        engine.player.cpu = engine.player.max_cpu
        engine.overclock_confirmation = True  # as if the player accepted the overclock warning

        assert engine.exploit_system.execute_exploit("threat_scan", engine.player.position)

        assert any(m in _logged_text(engine) for m in _messages("overheating"))

    def test_no_narrative_when_no_overheat(self, basic_game_engine):
        engine = basic_game_engine
        engine.player.heat = 0

        assert engine.exploit_system.execute_exploit("threat_scan", engine.player.position)

        assert not any(m in _logged_text(engine) for m in _messages("overheating"))


class TestNarrativeMessageContent:
    """Tests for narrative message content loading."""

    def test_narrative_manager_loads_messages(self):
        """Verify NarrativeManager loads messages from data."""
        manager = NarrativeManager()

        # Every category in narrative_content.json is loaded with its messages
        assert manager.messages["gateway_approach"] == _messages("gateway_approach")
        assert set(manager.shown_messages) == set(manager.messages)

    def test_get_message_with_unknown_category(self):
        """Verify get_message returns empty string for unknown category."""
        manager = NarrativeManager()

        msg = manager.get_message("nonexistent_category")
        assert msg == ""

    def test_level_flags_reset(self):
        """Verify level flags can be reset."""
        manager = NarrativeManager()

        # Trigger first blind spot (sets flag)
        manager.trigger_first_blind_spot()
        assert manager.level_flags["first_blind_spot"] is True

        # Reset
        manager.reset_level_flags()
        assert manager.level_flags["first_blind_spot"] is False

    def test_first_blind_spot_only_fires_once_per_level(self):
        """Verify first blind spot message only fires once per level."""
        manager = NarrativeManager()

        # First call should potentially return a message
        msg1 = manager.trigger_first_blind_spot()

        # Second call should return empty
        msg2 = manager.trigger_first_blind_spot()
        assert msg2 == ""

        # After reset, should work again
        manager.reset_level_flags()
        msg3 = manager.trigger_first_blind_spot()
        # msg3 could be empty if no messages configured, but flag should be set
        assert manager.level_flags["first_blind_spot"] is True
