#!/usr/bin/env python3
"""
Scenario Testing - Test Specific Gameplay Situations

Tests concrete scenarios that should work in the game.
This is the "traditional" testing approach - exact inputs, exact outputs.
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from tests.test_agent import GameTestAgent


class TestGameplayScenarios:
    """Test specific gameplay scenarios."""

    def test_scenario_heat_management(self):
        """
        Scenario: Player attacks multiple times, heat should increase.

        This tests the exact behavior we expect from combat.
        """
        agent = GameTestAgent(seed=42)

        # Spawn enemies to attack
        enemy1 = agent.spawn_enemy("bot", agent.player.x + 1, agent.player.y)
        enemy2 = agent.spawn_enemy("bot", agent.player.x + 2, agent.player.y)

        initial_heat = agent.player.heat

        # Attack first enemy
        agent.move_player(1, 0)  # Bump attack

        heat_after_1 = agent.player.heat
        assert heat_after_1 > initial_heat, "Heat should increase after attack"

        # Attack second enemy (if first one died, spawn another)
        if enemy1 not in agent.enemies:
            enemy2_pos = (agent.player.x + 1, agent.player.y)
            if enemy2_pos == (enemy2.x, enemy2.y):
                agent.move_player(1, 0)
                heat_after_2 = agent.player.heat
                assert heat_after_2 > heat_after_1, "Heat should keep increasing"

        print("\n=== Heat Management ===")
        print(f"Initial: {initial_heat}")
        print(f"After attack: {heat_after_1}")
        print(f"Heat gain: +{heat_after_1 - initial_heat}")

    def test_scenario_enemy_states(self):
        """
        Scenario: Enemy should become hostile when attacked.

        Tests the state machine transitions.
        """
        agent = GameTestAgent(seed=42)

        # Spawn an unaware enemy tough enough to survive one bump attack
        enemy = agent.spawn_enemy("bot", agent.player.x + 1, agent.player.y)
        enemy.max_cpu = 100
        enemy.cpu = 100

        from rsp.entities.base import EnemyState

        assert (
            enemy.state == EnemyState.UNAWARE
        ), f"Enemy started as {enemy.state.name}, expected UNAWARE"

        # Attack it
        agent.move_player(1, 0)

        assert enemy in agent.enemies, "Enemy should survive one hit"
        assert enemy.cpu < 100, "Bump attack should damage the enemy"
        assert (
            enemy.state == EnemyState.HOSTILE
        ), f"Enemy is {enemy.state.name} after attack, expected HOSTILE"

    def test_scenario_turn_advancement(self):
        """
        Scenario: Waiting advances the turn counter and cools the player.
        """
        from rsp.core.config import GameBalance

        agent = GameTestAgent(seed=42)
        agent.engine.enemies = []
        agent.player.heat = 20

        initial_turn = agent.turn

        agent.wait(5)

        assert (
            agent.turn == initial_turn + 5
        ), f"Turn counter should be {initial_turn + 5}, got {agent.turn}"
        assert agent.player.heat == 20 - 5 * GameBalance.HEAT_REDUCTION_NORMAL

    def test_scenario_gateway_progression(self, agent_with_guaranteed_gateway):
        """
        Scenario: Walking to the gateway and confirming moves to the next level.
        """
        agent = agent_with_guaranteed_gateway
        agent.engine.enemies = []

        assert agent.game_map.gateway is not None, "Fixture failed to provide gateway"
        assert agent.engine.level == 1
        gateway_x = agent.game_map.gateway.x
        gateway_y = agent.game_map.gateway.y

        agent.move_to(gateway_x, gateway_y, max_steps=500)

        assert (agent.player.x, agent.player.y) == (gateway_x, gateway_y), "Should reach gateway"
        dialogue = agent.engine.dialogue_state.get_active()
        assert dialogue is not None and "GATEWAY" in dialogue.title

        agent.engine.input_handler.dialogue_manager.handle_confirm()

        assert agent.engine.level == 2, "Confirming the gateway should load level 2"
        assert agent.engine.game_over is False

    def test_scenario_enemy_does_not_attack_through_walls(self):
        """
        Scenario: A hostile enemy cannot reach a player sealed in by walls.

        The player is boxed in on all 8 sides. Without the wall check the bot
        walks into the ring and attacks within 5 turns.
        """
        from rsp.entities.base import EnemyState, Position

        agent = GameTestAgent(seed=42)
        player_x, player_y = agent.player.x, agent.player.y

        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx or dy:
                    agent.game_map.walls.add((player_x + dx, player_y + dy))

        enemy_x, enemy_y = player_x + 2, player_y
        agent.game_map.walls.discard((enemy_x, enemy_y))
        enemy = agent.spawn_enemy("bot", enemy_x, enemy_y)
        enemy.state = EnemyState.HOSTILE
        enemy.last_seen_player = Position(player_x, player_y)

        initial_hp = agent.player.cpu

        agent.wait(5)

        assert not enemy.position.is_adjacent_to(agent.player.position), "Enemy got through walls"
        assert agent.player.cpu == initial_hp, "Player took damage from enemy through wall!"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
