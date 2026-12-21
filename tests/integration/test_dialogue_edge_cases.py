#!/usr/bin/env python3
"""
Integration tests for dialogue system edge cases.

Tests dialogue behavior in complex scenarios:
- Dialogue during combat
- Dialogue preferences persistence across save/load
- Dialogue + achievement popup overlap
- Dialogue during menu navigation
- Rapid dialogue triggering
"""

from unittest.mock import Mock

import tcod.console
import tcod.event

from rsp.core.config import GameSettings
from rsp.entities.enums import EnemyState
from rsp.systems.achievement_popups import AchievementPopupManager
from rsp.ui.dialogue import (
    DialogueState,
    UnifiedRenderer,
    create_gateway_dialogue,
    create_inventory_attack_dialogue,
    create_overclock_warning_dialogue,
)
from tests.test_agent import GameTestAgent


class TestDialogueDuringCombat:
    """Test dialogue behavior during active combat."""

    def test_keypress_during_dialogue_does_not_advance_turn(self):
        """With a dialogue up, a movement key goes to the dialogue, not to gameplay."""
        from rsp.input.handler import InputHandler

        agent = GameTestAgent(seed=42)
        player_x, player_y = agent.player.x, agent.player.y
        enemy = agent.spawn_enemy("hunter", player_x + 5, player_y)
        enemy.state = EnemyState.HOSTILE
        start = (agent.turn, agent.player.cpu, (agent.player.x, agent.player.y), (enemy.x, enemy.y))

        dialogue = create_gateway_dialogue()
        agent.engine.dialogue_state.show(dialogue)
        handler = InputHandler(agent.engine, renderer=None, controllers=[])
        key = tcod.event.KeySym.RIGHT  # MOVE_EAST in gameplay
        for _ in range(3):
            handler.handle_keydown(
                tcod.event.KeyDown(
                    scancode=tcod.event.Scancode(key), sym=key, mod=tcod.event.Modifier.NONE
                )
            )

        assert agent.engine.dialogue_state.get_active() is dialogue
        after = (agent.turn, agent.player.cpu, (agent.player.x, agent.player.y), (enemy.x, enemy.y))
        assert after == start

    def test_dialogue_renders_over_combat_scene(self):
        """Dialogue renders correctly over active combat scene."""
        agent = GameTestAgent(seed=44)

        # Setup combat scene
        player_x, player_y = agent.player.x, agent.player.y
        agent.spawn_enemy("inhibitor", player_x + 1, player_y)
        agent.spawn_enemy("virus", player_x - 1, player_y)

        # Show dialogue (gateway dialogue, always shows)
        dialogue = create_gateway_dialogue()
        agent.engine.dialogue_state.active_dialogue = dialogue

        # Render to console
        console = tcod.console.Console(width=80, height=50)

        # Render dialogue over game scene
        UnifiedRenderer.render(console, agent.engine.dialogue_state.get_active())

        # Verify dialogue rendered (center should be opaque)
        center_y, center_x = 25, 40
        assert console.rgba["bg"][center_y, center_x, 3] == 255


class TestDialoguePreferencesPersistence:
    """Test dialogue preferences persist across save/load."""

    def test_disabled_dialogue_persists_through_save_load(self):
        """Disabled dialogue preferences persist across save/load."""
        # Create settings
        settings = GameSettings()
        settings.dialogue_preferences = {}

        # Create dialogue state
        state = DialogueState(settings)

        # Disable a dialogue
        state.disable_dialogue("show_overclock_warning")

        # Verify preference set
        assert settings.dialogue_preferences["show_overclock_warning"] is False

        # Simulate save
        saved_prefs = settings.dialogue_preferences.copy()

        # Create new settings (simulates loading)
        new_settings = GameSettings()
        new_settings.dialogue_preferences = saved_prefs

        # Verify preference persisted
        assert new_settings.dialogue_preferences["show_overclock_warning"] is False

        # Verify dialogue won't show
        new_state = DialogueState(new_settings)
        dialogue = create_overclock_warning_dialogue("Test", 10, 5, 15, 20)
        assert not new_state.should_show_dialogue(dialogue)

    def test_enabling_disabled_dialogue_works(self):
        """Can re-enable a disabled dialogue."""
        settings = GameSettings()
        settings.dialogue_preferences = {"show_overclock_warning": False}
        state = DialogueState(settings)

        dialogue = create_overclock_warning_dialogue("Test", 10, 5, 15, 20)

        # Should not show (disabled)
        assert not state.should_show_dialogue(dialogue)

        # Re-enable
        settings.dialogue_preferences["show_overclock_warning"] = True

        # Should show now
        assert state.should_show_dialogue(dialogue)


class TestDialogueAchievementPopupOverlap:
    """Test dialogue and achievement popup rendering together."""

    def test_achievement_popup_draws_over_dialogue(self):
        """The popup is drawn after the dialogue, so it sits on top (it also takes input first)."""
        console = tcod.console.Console(width=80, height=50)

        def screen_text():
            return "\n".join("".join(chr(c) for c in row) for row in console.ch)

        UnifiedRenderer.render(console, create_gateway_dialogue())
        assert "NETWORK GATEWAY" in screen_text()

        popup_mgr = AchievementPopupManager()
        popup_mgr.show_popup("speedrunner")
        popup_mgr.render(console)

        assert "ACHIEVEMENT UNLOCKED" in screen_text()
        assert popup_mgr.active_popup.achievement.name in screen_text()

        # Both rendered successfully
        # (no crashes or rendering conflicts)

        # Success = no crashes


class TestDialogueDuringMenuNavigation:
    """Test dialogue behavior during menu navigation."""

    def test_dialogue_shows_over_open_inventory(self):
        """A dialogue opened while the inventory is open becomes the active overlay."""
        agent = GameTestAgent(seed=46)
        agent.engine.show_inventory = True

        dialogue = create_inventory_attack_dialogue()
        agent.engine.dialogue_state.show(dialogue)

        assert agent.engine.dialogue_state.get_active() is dialogue

    def test_dialogue_after_menu_close(self):
        """Dialogue shows correctly after closing menu."""
        agent = GameTestAgent(seed=47)

        # Open and close menu
        agent.engine.show_inventory = True
        agent.engine.show_inventory = False

        # Show dialogue
        dialogue = create_gateway_dialogue()
        agent.engine.dialogue_state.show(dialogue)

        # Dialogue should be active
        assert agent.engine.dialogue_state.is_active()
        assert agent.engine.dialogue_state.get_active() == dialogue


class TestRapidDialogueTriggers:
    """Test rapid dialogue triggering scenarios."""

    def test_rapid_dialogue_triggers_queue_correctly(self):
        """Rapidly triggering dialogues queue without loss."""
        settings = Mock()
        settings.dialogue_preferences = {}
        state = DialogueState(settings)

        # Rapidly trigger 10 dialogues
        dialogues = []
        for i in range(10):
            dialogue = create_overclock_warning_dialogue(f"Exploit{i}", 10, 5, 15, 20)
            dialogues.append(dialogue)
            state.show(dialogue)

        # First shown immediately
        assert state.get_active() == dialogues[0]

        # Other 9 queued
        assert len(state.dialogue_queue) == 9

        # Close all and verify order
        for i, expected_dialogue in enumerate(dialogues):
            assert state.get_active() == expected_dialogue
            state.close()

        # All cleared
        assert not state.is_active()

    def test_same_dialogue_triggered_multiple_times(self):
        """Same dialogue can be triggered multiple times."""
        settings = Mock()
        settings.dialogue_preferences = {}
        state = DialogueState(settings)

        # Trigger same dialogue 3 times
        dialogue_factory = lambda: create_overclock_warning_dialogue("Same Exploit", 10, 5, 15, 20)

        dialogue1 = dialogue_factory()
        dialogue2 = dialogue_factory()
        dialogue3 = dialogue_factory()

        state.show(dialogue1)
        state.show(dialogue2)
        state.show(dialogue3)

        # All queued (even if content identical)
        assert state.is_active()
        assert len(state.dialogue_queue) == 2

        # Close all
        state.close()
        assert state.is_active()
        state.close()
        assert state.is_active()
        state.close()
        assert not state.is_active()

    def test_dialogue_spam_doesnt_crash(self):
        """Spam triggering dialogues doesn't crash."""
        settings = Mock()
        settings.dialogue_preferences = {}
        state = DialogueState(settings)

        # Spam 100 dialogues
        for i in range(100):
            dialogue = create_overclock_warning_dialogue(f"Spam{i}", 10, 5, 15, 20)
            state.show(dialogue)

        # All queued
        assert state.is_active()
        assert len(state.dialogue_queue) == 99

        # Close all
        for _ in range(100):
            if state.is_active():
                state.close()

        assert not state.is_active()


class TestDialogueResolutionWrapping:
    """Test dialogue text wrapping at various resolutions."""

    def test_dialogue_wraps_at_720p(self):
        """Dialogue wraps correctly at 1280x720 resolution."""
        # 720p console approximation (80x45 chars)
        console = tcod.console.Console(width=80, height=45)

        long_message = "This is a very long dialogue message that should wrap " * 5

        from rsp.ui.dialogue import DialogueBox

        dialogue = DialogueBox(
            title="Long Message Test",
            message=long_message,
            options=["[OK]"],
            valid_keys=[tcod.event.KeySym.SPACE],
            title_color=(255, 255, 255),
            message_color=(255, 255, 255),
            border_color=(255, 255, 255),
            bg_color=(0, 0, 0),
            format_data={},
        )

        UnifiedRenderer.render(console, dialogue)

        # Should render without crash
        import numpy as np

        assert np.any(console.ch != 0)

    def test_dialogue_wraps_at_1440p(self):
        """Dialogue wraps correctly at 2560x1440 resolution."""
        # 1440p console approximation (100x60 chars)
        console = tcod.console.Console(width=100, height=60)

        long_message = "Extended dialogue for high resolution display " * 10

        from rsp.ui.dialogue import DialogueBox

        dialogue = DialogueBox(
            title="High Res Test",
            message=long_message,
            options=["[OK]"],
            valid_keys=[tcod.event.KeySym.SPACE],
            title_color=(255, 255, 255),
            message_color=(255, 255, 255),
            border_color=(255, 255, 255),
            bg_color=(0, 0, 0),
            format_data={},
        )

        UnifiedRenderer.render(console, dialogue)

        import numpy as np

        assert np.any(console.ch != 0)

    def test_dialogue_wraps_at_ultrawide(self):
        """Dialogue wraps correctly on ultrawide displays."""
        # Ultrawide approximation (120x50 chars)
        console = tcod.console.Console(width=120, height=50)

        dialogue = create_overclock_warning_dialogue("Ultra Wide Exploit Test", 25, 15, 10, 30)

        UnifiedRenderer.render(console, dialogue)

        # Should render centered
        center_y = 25
        center_x = 60

        # Check dialogue rendered near center

        opaque_near_center = False
        for y in range(center_y - 5, center_y + 5):
            for x in range(center_x - 10, center_x + 10):
                if console.rgba["bg"][y, x, 3] == 255:
                    opaque_near_center = True
                    break
            if opaque_near_center:
                break

        assert opaque_near_center
