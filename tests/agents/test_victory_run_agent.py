#!/usr/bin/env python3
"""
Victory Run Agent Tests

Plays a full headless run from level 1 to the victory screen:
- Pathfinds to the real gateway on each level
- Confirms the gateway through the real dialogue confirm handler
- Checks level progression 1 -> 2 -> 3 and the victory state

This is the only playthrough-to-victory test, so it asserts every step.
"""

from rsp.input.dialogue import DialogueInputManager
from tests.test_agent import GameTestAgent

FINAL_LEVEL = 3


class VictoryRunAgent(GameTestAgent):
    """
    Agent that walks to the gateway on every level and confirms it.

    Enemies are cleared at the start of each level so the run is deterministic and
    tests level flow, not combat (combat outcomes are covered by BarbarianAgent).
    """

    def __init__(self, seed=None, max_steps_per_level=500):
        super().__init__(seed=seed, level=1)
        self.max_steps_per_level = max_steps_per_level
        self.dialogue_input = DialogueInputManager(self.engine)
        self.levels_seen = [self.engine.level]
        self.gateway_titles = []

    def reach_gateway(self) -> bool:
        """Clear enemies, then pathfind onto this level's gateway."""
        self.engine.enemies.clear()
        gateway = self.game_map.gateway
        if gateway is None:
            return False
        return self.move_to(gateway.x, gateway.y, max_steps=self.max_steps_per_level)

    def confirm_gateway(self) -> bool:
        """Confirm the gateway dialogue the same way the Y key does."""
        dialogue = self.engine.dialogue_state.get_active()
        if dialogue is None or "GATEWAY" not in dialogue.title:
            return False
        self.gateway_titles.append(dialogue.title)
        self.dialogue_input.handle_confirm()
        return True

    def run_to_victory(self) -> str:
        """
        Play levels 1-3.

        Returns:
            "victory", or the step that failed: "no_path", "no_dialogue", "died"
        """
        for _ in range(FINAL_LEVEL):
            if not self.reach_gateway():
                return "no_path"
            if self.player.cpu <= 0:
                return "died"
            if not self.confirm_gateway():
                return "no_dialogue"
            self.levels_seen.append(self.engine.level)
            if self.engine.game_state.show_victory_screen:
                return "victory"
        return "no_victory"


class TestVictoryRunAgent:
    """Full playthrough to the victory screen."""

    def test_full_run_reaches_victory(self):
        """Gateways on levels 1, 2 and 3 lead to the victory screen."""
        agent = VictoryRunAgent(seed=12345)

        status = agent.run_to_victory()

        assert status == "victory", f"Run stopped with {status} on level {agent.engine.level}"
        # Level 1 -> 2 -> 3, then the final gateway pushes past 3 into victory
        assert agent.levels_seen == [1, 2, 3, 4]
        assert agent.gateway_titles[-1] == "FINAL GATEWAY"
        assert agent.engine.game_state.show_victory_screen
        assert agent.engine.game_over
        assert agent.player.cpu > 0
        assert agent.engine.dialogue_state.get_active() is None

    def test_gateway_needs_confirmation(self):
        """Standing on the gateway only opens the dialogue; the level changes on confirm."""
        agent = VictoryRunAgent(seed=12345)

        assert agent.reach_gateway()
        assert agent.engine.level == 1, "Level must not change before confirmation"
        assert "GATEWAY" in agent.engine.dialogue_state.get_active().title

        assert agent.confirm_gateway()
        assert agent.engine.level == 2
        assert not agent.engine.game_over
        assert (agent.player.x, agent.player.y) != (
            agent.game_map.gateway.x,
            agent.game_map.gateway.y,
        ), "Player should start the new level away from its gateway"
