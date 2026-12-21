#!/usr/bin/env python3
"""
First 5 Minutes Smoke Test

Checks the opening of a run: the game starts in a sane state, the player can
act, the world reacts (enemies act, field of view follows the player), and
separate games do not share state.
"""

from tests.test_agent import GameTestAgent


class TestFirst5MinutesSmoke:
    """Smoke test for the first minutes of gameplay."""

    def test_no_immediate_crash_on_startup(self):
        """A new game starts alive, on turn 0, not game over."""
        agent = GameTestAgent(seed=42)

        assert agent.engine is not None
        assert agent.player is not None
        assert agent.game_map is not None
        assert agent.message_log is not None

        state = agent.get_state()
        assert state["player_hp"] > 0
        assert state["turn"] == 0
        assert not state["game_over"]

    def test_game_state_updates_correctly(self):
        """Moving advances the turn and changes the player position."""
        agent = GameTestAgent(seed=42)

        initial_state = agent.get_state()

        agent.move_player(1, 0)
        agent.move_player(0, 1)

        new_state = agent.get_state()
        assert new_state["turn"] > initial_state["turn"]
        assert new_state["player_pos"] != initial_state["player_pos"]

    def test_player_can_wait(self):
        """Waiting advances one turn per wait without ending the game."""
        agent = GameTestAgent(seed=42)

        initial_turn = agent.turn
        for _ in range(5):
            agent.wait()

        assert agent.turn == initial_turn + 5
        assert not agent.engine.game_over

    def test_fov_follows_player(self):
        """Visible tiles are recomputed around the player's new position."""
        agent = GameTestAgent(seed=42)
        vision = agent.player.get_vision_range()
        start = (agent.player.x, agent.player.y)
        assert start in agent.engine.visible_tiles

        # Pick a floor tile well outside the starting view
        target = None
        for y in range(agent.game_map.height):
            for x in range(agent.game_map.width):
                far = max(abs(x - start[0]), abs(y - start[1])) > 2 * vision + 2
                if far and (x, y) not in agent.game_map.walls:
                    target = (x, y)
                    break
            if target:
                break
        assert target is not None, "Map has no floor tile far from the start"

        agent.player.x, agent.player.y = target
        agent.wait()

        visible = agent.engine.visible_tiles
        assert target in visible, "New position should be visible"
        assert start not in visible, "Old position is out of range and should not be visible"

    def test_enemies_exist_and_active(self):
        """Enemies spawn with valid stats."""
        agent = GameTestAgent(seed=42)

        enemies = agent.enemies
        assert len(enemies) > 0

        for enemy in enemies:
            assert enemy.cpu > 0
            assert enemy.x >= 0 and enemy.y >= 0
            assert enemy.state is not None

    def test_enemies_act_while_player_waits(self):
        """Enemies move or change state while the player waits."""
        agent = GameTestAgent(seed=42)

        before = [(e.x, e.y, e.state) for e in agent.enemies]
        agent.wait(10)
        after = [(e.x, e.y, e.state) for e in agent.enemies]

        changed = sum(1 for b, a in zip(before, after) if b != a)
        assert changed > 0, "No enemy moved or changed state in 10 turns"

    def test_multiple_game_instances(self):
        """Two games are independent."""
        agent1 = GameTestAgent(seed=42)
        agent2 = GameTestAgent(seed=43)

        agent1.move_player(1, 0)

        assert agent1.turn == 1
        assert agent2.turn == 0
