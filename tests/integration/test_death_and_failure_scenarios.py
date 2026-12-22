"""
Death and Failure Scenario Integration Tests

Tests complete game-over and failure scenarios:
- Player death from enemy attacks
- Player death from overheating
- Player death from CPU depletion
- Game over flow and save deletion
- Failure state recovery and retry
- Edge cases in death detection
- Post-death cleanup

These tests verify the complete death workflow integrates correctly with:
- Combat system
- Temperature management
- Save system (save deletion on death)
- UI/message system
- Game state management
"""

from unittest.mock import Mock

import pytest


class TestCombatDeath:
    """Test player death from combat."""

    def test_player_survives_with_1_cpu(self, basic_game_engine):
        """Test player survives with exactly 1 CPU remaining."""
        engine = basic_game_engine

        # Set player to 1 CPU
        engine.player.cpu = 1
        engine.game_over = False

        # Process turn - player should survive
        engine.process_turn()

        # Verify player still alive (CPU might decrease slightly from background effects)
        assert engine.player.cpu > 0, "Player should survive with positive CPU"
        assert not engine.game_over, "Game should not be over"

class TestOverheatDeath:
    """Test player death from overheating."""

    def test_cooling_prevents_overheat_death(self, basic_game_engine):
        """Test that using cooling prevents overheat death."""
        engine = basic_game_engine

        # Set player to dangerous heat levels
        engine.player.heat = engine.player.max_heat - 10
        engine.player.cpu = 20

        assert len(engine.game_map.cooling_nodes) > 0, "Level should have cooling nodes"
        cooling_node = list(engine.game_map.cooling_nodes)[0]

        # Move player to cooling node
        engine.player.x = cooling_node[0]
        engine.player.y = cooling_node[1]

        initial_heat = engine.player.heat

        # Process turn (should cool down)
        engine.maybe_process_turn()

        # Heat also decays a little every turn on its own (about 2), so require
        # a drop that only the node can explain
        assert engine.player.heat <= initial_heat - 10, "Cooling node should reduce heat"


class TestDeathEdgeCases:
    """Test edge cases in death detection and handling."""

    def test_death_during_level_transition_prevented(self, basic_game_engine):
        """Test that player cannot die during level transition."""
        engine = basic_game_engine

        # Position player on gateway
        gateway = engine.game_map.gateway
        engine.player.x = gateway.x
        engine.player.y = gateway.y

        # Set player to low CPU
        engine.player.cpu = 1

        # Trigger level transition
        engine.next_level()

        # Player should survive level transition even with low CPU
        assert engine.player.cpu > 0, "Player CPU should be preserved or healed during transition"
        assert not engine.game_over, "Player should not die during level transition"


class TestFailureRecovery:
    """Test recovery from near-failure states."""

    def test_recovery_from_critical_cpu(self, basic_game_engine):
        """Test player can recover from critically low CPU."""
        engine = basic_game_engine

        # Set player to critical CPU
        engine.player.cpu = 2

        assert len(engine.game_map.cpu_recovery_nodes) > 0, "Level should have CPU nodes"
        cpu_node = list(engine.game_map.cpu_recovery_nodes)[0]

        # Move to CPU node
        engine.player.x = cpu_node[0]
        engine.player.y = cpu_node[1]

        # Process turn
        engine.maybe_process_turn()

        # Verify CPU recovered
        assert engine.player.cpu > 2, "CPU should recover from node"
        assert not engine.game_over, "Player should survive with recovery"

class TestDeathDialogueDismissal:
    """Test that death dialogue dismissal works correctly with both keyboard and mouse."""

    def test_death_dialogue_dismissal_with_keyboard(self, basic_game_engine):
        """Test that dismissing death dialogue with keyboard returns False (exit to menu)."""

        from rsp.input.handler import InputHandler
        from rsp.ui.dialogue import create_death_dialogue

        engine = basic_game_engine
        input_handler = InputHandler(engine)

        # Close any intro dialogues that GameEngine shows on startup
        engine.dialogue_state.close()

        # Show death dialogue
        death_dialogue = create_death_dialogue()
        engine.dialogue_state.show(death_dialogue)

        # Verify dialogue is active and is the death dialogue
        assert engine.dialogue_state.is_active()
        active_dlg = engine.dialogue_state.get_active()
        assert "PURGED" in active_dlg.title, f"Expected death dialogue, got {active_dlg.title}"

        # Handle the input (simulates pressing ESC to dismiss)
        result = input_handler._handle_dialogue_dismiss()

        # For death dialogue, should return False (exit to menu)
        assert not result, "Death dialogue dismissal should return False to exit to menu"
        assert not engine.dialogue_state.is_active(), "Dialogue should be closed"

    def test_death_dialogue_dismissal_with_mouse_click(self, basic_game_engine):
        """Test that dismissing death dialogue with mouse click returns False (exit to menu)."""
        import tcod.event

        from rsp.input.handler import InputHandler
        from rsp.ui.dialogue import create_death_dialogue

        engine = basic_game_engine
        input_handler = InputHandler(engine)

        # Close any intro dialogues that GameEngine shows on startup
        engine.dialogue_state.close()

        # Show death dialogue
        death_dialogue = create_death_dialogue()
        engine.dialogue_state.show(death_dialogue)

        # Store render coordinates (normally done by renderer)
        engine.dialogue_state.last_render_coords = {
            "box_x": 10,
            "box_y": 10,
            "box_width": 60,
            "box_height": 20,
            "options_y": 28,
            "options_x": 15,  # Starting x position of options text
            "options_width": 30,  # Width of options text
            "num_options": 1,  # Single option for death dialogue
            "option_positions": [(15, 28)],
        }

        # Verify dialogue is active
        assert engine.dialogue_state.is_active()
        active_dlg = engine.dialogue_state.get_active()
        assert "PURGED" in active_dlg.title, f"Expected death dialogue, got {active_dlg.title}"

        # Simulate left click on dialogue button
        # The code expects PIXEL coordinates and converts them to tiles
        # With 800x600 window and 80x50 console: pixels_per_tile = 10 (x), 12 (y)
        # To click tile (15, 28), we need pixel (150, 336)
        class MockPosition:
            def __init__(self, x, y):
                self.x = x
                self.y = y

        event = Mock()
        event.position = MockPosition(150, 336)  # Pixel coords -> converts to tile (15, 28)
        event.button = tcod.event.MouseButton.LEFT

        # Handle the dialogue left click
        result = input_handler._handle_dialogue_left_click(event)

        # For death dialogue, should return False (exit to menu)
        assert not result, "Death dialogue click dismissal should return False to exit to menu"
        assert not engine.dialogue_state.is_active(), "Dialogue should be closed"

    def test_normal_dialogue_dismissal_returns_true(self, basic_game_engine):
        """Test that dismissing non-death dialogue returns True (continue game)."""
        import tcod.event

        from rsp.entities.base import Colors
        from rsp.input.handler import InputHandler
        from rsp.ui.dialogue import DialogueBox

        engine = basic_game_engine
        input_handler = InputHandler(engine)

        # Close any intro dialogues that GameEngine shows on startup
        engine.dialogue_state.close()

        # Show normal dialogue (not death)
        normal_dialogue = DialogueBox(
            title="TEST DIALOGUE",
            message="This is a test.",
            options=["[ENTER] OK"],
            valid_keys=[tcod.event.KeySym.RETURN],
            title_color=Colors.CYAN,
            message_color=Colors.WHITE,
            border_color=Colors.CYAN,
            bg_color=(0, 0, 0),
            format_data={},
        )
        engine.dialogue_state.show(normal_dialogue)

        # Verify dialogue is active
        assert engine.dialogue_state.is_active()

        # Handle dismiss
        result = input_handler._handle_dialogue_dismiss()

        # For normal dialogue, should return True (continue game)
        assert result, "Normal dialogue dismissal should return True to continue game"
        assert not engine.dialogue_state.is_active(), "Dialogue should be closed"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
