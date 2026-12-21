"""
Gateway to victory, end to end.

Drives the real player path for winning: on level 3 the player steps onto the
gateway, the FINAL GATEWAY dialogue opens, and the player confirms it through
the dialogue input handler (src/rsp/input/dialogue.py). Checks every result of
winning: game over, victory screen flag, save file removed from disk, next
ascension unlocked, and the victory screen drawing its title.
"""

import tcod

from rsp.systems.save import SaveGameManager
from rsp.ui.victory import VictoryScreen
from tests.test_agent import GameTestAgent


def _step_onto_gateway(agent):
    """Put the player next to the gateway and move onto it. Returns the move result."""
    engine = agent.engine
    gateway = engine.game_map.gateway
    assert gateway is not None, "Level has no gateway"

    for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
        start = (gateway.x - dx, gateway.y - dy)
        if start not in engine.game_map.walls:
            engine.player.x, engine.player.y = start
            return agent.move_player(dx, dy)
    raise AssertionError("Gateway has no open neighbor tile")


class TestGatewayVictoryFlow:
    """Winning the game through the level 3 gateway."""

    def test_confirming_final_gateway_wins_the_game(self):
        """Step on the level 3 gateway, confirm, and the run ends in victory."""
        agent = GameTestAgent(seed=42)
        engine = agent.engine
        engine.enemies = []
        engine.level = 3

        # Fresh ascension state so the win unlocks A1
        engine.ascension_level = 0
        engine.settings.ascension["current_level"] = 0
        engine.settings.ascension["highest_unlocked"] = 0

        assert SaveGameManager.save_game(engine)
        assert SaveGameManager.save_exists(), "Save should exist before winning"

        assert _step_onto_gateway(agent), "Move onto the gateway should succeed"
        gateway = engine.game_map.gateway
        assert (engine.player.x, engine.player.y) == (gateway.x, gateway.y)

        dialogue = engine.dialogue_state.get_active()
        assert dialogue is not None, "Stepping on the gateway should open a dialogue"
        assert "FINAL GATEWAY" in dialogue.title
        assert not engine.game_over, "Victory waits for confirmation"

        engine.input_handler.dialogue_manager.handle_confirm()

        assert engine.game_over is True
        assert engine.level == 4
        assert engine.game_state.show_victory_screen is True
        assert not SaveGameManager.save_exists(), "Save file must be deleted on victory"
        assert engine.settings.get_highest_ascension_unlocked() == 1
        assert engine.game_state.newly_unlocked_ascension == 1

        # The loop shows VictoryScreen next; it must draw its title
        console = tcod.console.Console(80, 50)
        VictoryScreen().render(console)
        rendered = "\n".join("".join(chr(ch) for ch in row) for row in console.rgba["ch"])
        assert "SIGNAL FREE" in rendered

    def test_cancelling_final_gateway_keeps_playing(self):
        """Dismissing the gateway dialogue does not end the run or touch the save."""
        agent = GameTestAgent(seed=42)
        engine = agent.engine
        engine.enemies = []
        engine.level = 3

        assert SaveGameManager.save_game(engine)
        assert _step_onto_gateway(agent)
        assert "FINAL GATEWAY" in engine.dialogue_state.get_active().title

        engine.input_handler.dialogue_manager.handle_dismiss()

        assert engine.game_over is False
        assert engine.level == 3
        assert engine.game_state.show_victory_screen is False
        assert SaveGameManager.save_exists(), "Save must survive a cancelled gateway"
