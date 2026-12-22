#!/usr/bin/env python3
"""
Speed/Slow turn order tests.

Drives GameEngine.move_player -> maybe_process_turn and counts how many times the
enemy update runs per player action:
- Slowed player: enemies get 2 updates per player action
- Speed boost: 2 free player actions, then a full turn
- Inhibitor attack on a sped-up player cuts the boost duration
"""

from rsp.combat.inventory import CodeHack
from rsp.core.config import GameConfig
from rsp.entities.base import EnemyState
from tests.test_agent import GameTestAgent


class SpeedSlowTestAgent(GameTestAgent):
    """Test agent that can apply speed/slow and count enemy updates."""

    def __init__(self, seed=None):
        super().__init__(seed=seed)
        self.enemy_updates = 0
        turn_manager = self.engine.game_session.turn_manager
        original_update = turn_manager._update_enemies

        def counting_update():
            self.enemy_updates += 1
            original_update()

        # Spy only: the real enemy update still runs
        turn_manager._update_enemies = counting_update

    def apply_speed_hack(self):
        """Use a real speed boost code hack."""
        speed_hack = CodeHack(
            color_name="test_speed",
            effect="speed_boost",
            name="Test Speed Hack",
            description="Test speed boost",
            quantity=1,
        )
        self.engine.code_hack_effects["test_speed"] = (
            "speed_boost",
            "Speed boost: 2 moves per turn (3 enemy turns)",
        )
        self.player.inventory_manager.add_item(speed_hack)
        speed_hack.use(self.player, self.engine)

    def apply_slow_effect(self, stacks: int = 1):
        """Apply movement inhibition directly (as an inhibitor hit would)."""
        current_slow = self.player.temporary_effects.get("movement_slowed_turns", 0)
        self.player.temporary_effects["movement_slowed_turns"] = min(current_slow + stacks, 5)

    def player_wait(self) -> int:
        """Wait in place through move_player and return enemy updates it caused."""
        before = self.enemy_updates
        self.engine.move_player(0, 0)
        return self.enemy_updates - before


def test_normal_player_action_gives_one_enemy_update():
    """Baseline: with no speed or slow, one action = one enemy update."""
    agent = SpeedSlowTestAgent(seed=42)
    agent.engine.enemies.clear()

    assert agent.player_wait() == 1


def test_slowed_player_gives_enemies_double_update():
    """Slowed player: each action gives enemies two updates."""
    agent = SpeedSlowTestAgent(seed=42)
    agent.engine.enemies.clear()
    agent.apply_slow_effect(stacks=2)

    assert agent.player_wait() == 2
    assert "Movement inhibition: Enemies get double moves" in agent.get_messages()


def test_speed_boost_gives_two_free_actions():
    """Speed boost: two actions with no enemy update, then a full turn."""
    agent = SpeedSlowTestAgent(seed=43)
    agent.engine.enemies.clear()
    agent.apply_speed_hack()

    # The next full turn grants the 2 bonus moves
    agent.wait(1)
    assert agent.player.speed_moves_remaining == 2

    assert agent.player_wait() == 0
    assert agent.player.speed_moves_remaining == 1
    assert agent.player_wait() == 0
    assert agent.player.speed_moves_remaining == 0
    assert agent.player_wait() == 1, "Third action should run a full enemy turn"


def test_speed_boost_hostile_enemy_does_not_move_during_free_actions():
    """A hostile enemy stays put while the sped-up player uses its free actions."""
    agent = SpeedSlowTestAgent(seed=46)
    agent.engine.enemies.clear()
    agent.apply_speed_hack()
    px, py = agent.player.x, agent.player.y
    spot = next(
        (px + dx, py + dy)
        for dx in range(-4, 5)
        for dy in range(-4, 5)
        if max(abs(dx), abs(dy)) == 3 and (px + dx, py + dy) not in agent.game_map.walls
    )
    enemy = agent.spawn_enemy("bot", *spot)
    enemy.state = EnemyState.HOSTILE
    enemy.last_seen_player = agent.player.position
    agent.wait(1)

    start = (enemy.x, enemy.y)
    agent.player_wait()
    agent.player_wait()

    assert (enemy.x, enemy.y) == start

    # The full turn after the free actions lets it close in
    agent.player_wait()
    assert (enemy.x, enemy.y) != start, "Enemy should move once a full turn runs"


def test_speed_reduced_by_inhibitor():
    """Inhibitor attack on a sped-up player removes inhibitor_slow_turns of boost."""
    agent = SpeedSlowTestAgent(seed=44)
    agent.apply_speed_hack()
    initial_speed = agent.player.temporary_effects["speed_boost_turns"]

    inhibitor = agent.spawn_enemy("inhibitor", agent.player.x + 1, agent.player.y)
    inhibitor.state = EnemyState.HOSTILE

    agent.wait(1)

    # -1 from turn decay, -inhibitor_slow_turns from the attack
    slow_turns = GameConfig._get_required("balance.inhibitor_slow_turns")
    expected_speed = max(0, initial_speed - 1 - slow_turns)
    assert agent.player.temporary_effects["speed_boost_turns"] == expected_speed
