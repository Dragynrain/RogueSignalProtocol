"""
Multi-enemy integration tests: simultaneous attacks, independent patrols,
admin alongside normal enemies.

Alert chains and queue invalidation are pinned in test_combat_ai_rules.py.
"""

import pytest

from rsp.entities.base import EnemyState, Position
from tests.fixtures.simple_fixtures import enemy_builder


class TestSimultaneousCombat:
    """Test multiple enemies attacking simultaneously."""

    def test_multiple_enemies_attack_same_turn(self, basic_game_engine):
        """Test multiple adjacent enemies can attack on same turn."""

        # Position player
        basic_game_engine.player.position = Position(20, 20)
        basic_game_engine.player.cpu = 100

        # Create adjacent hostile enemies
        bot1 = enemy_builder("bot", pos=(21, 20))
        bot2 = enemy_builder("bot", pos=(19, 20))
        bot3 = enemy_builder("bot", pos=(20, 21))

        for bot in [bot1, bot2, bot3]:
            bot.state = EnemyState.HOSTILE

        basic_game_engine.enemies = [bot1, bot2, bot3]

        initial_cpu = basic_game_engine.player.cpu

        # Process turn (all enemies should attack)
        basic_game_engine.process_turn()

        # Every adjacent hostile bot attacks in the same turn
        expected = initial_cpu - sum(bot.type_data.damage for bot in [bot1, bot2, bot3])
        assert basic_game_engine.player.cpu == expected


class TestPatrolCoordination:
    """Test patrol enemy coordination."""

    def test_multiple_patrols_independent_routes(self, basic_game_engine):
        """Test multiple patrol enemies follow independent routes."""

        # Find valid spawn positions
        valid_positions = []
        for x in range(10, 40, 5):
            for y in range(10, 40, 5):
                pos = Position(x, y)
                if not basic_game_engine.game_map.is_wall(pos):
                    valid_positions.append(pos)
                    if len(valid_positions) >= 3:
                        break
            if len(valid_positions) >= 3:
                break

        # Create patrol enemies with routes
        patrols = []
        for pos in valid_positions[:3]:
            patrol = basic_game_engine.enemy_manager.spawn_enemy(pos, "patrol")
            patrol.state = EnemyState.UNAWARE
            patrols.append(patrol)

        # Verify patrols have routes
        for patrol in patrols:
            assert hasattr(patrol, "patrol_points"), "Patrol should have route"
            assert len(patrol.patrol_points) > 0, "Patrol should have patrol points"


class TestAdminCoordination:
    """Test admin enemy coordination with normal enemies."""

    def test_admin_coordinates_with_normal_enemies(self, basic_game_engine):
        """Test admin works alongside normal enemies."""

        # Position player
        basic_game_engine.player.position = Position(25, 25)

        # Create admin and normal enemies
        admin = enemy_builder("admin", pos=(40, 40))
        scanner = enemy_builder("scanner", pos=(20, 20))
        bot = enemy_builder("bot", pos=(22, 22))

        scanner.state = EnemyState.UNAWARE
        bot.state = EnemyState.UNAWARE

        basic_game_engine.enemies = [admin, scanner, bot]

        # Process turns
        for _ in range(5):
            basic_game_engine.process_turn()

        # Verify all enemies function together
        assert len(basic_game_engine.enemies) >= 3, "All enemies should coexist"
        assert admin.state == EnemyState.HOSTILE, "Admin should be hostile"

    def test_admin_always_sees_player_coordination(self, basic_game_engine):
        """Test admin's omniscient vision doesn't break normal enemy behavior."""

        # Position player in shadow
        shadow_pos = Position(20, 20)
        basic_game_engine.game_map.blind_spots.add((shadow_pos.x, shadow_pos.y))
        basic_game_engine.player.position = shadow_pos

        # Create admin far away and normal enemy nearby
        admin = enemy_builder("admin", pos=(50, 50))
        scanner = enemy_builder("scanner", pos=(25, 20))
        scanner.state = EnemyState.UNAWARE

        basic_game_engine.enemies = [admin, scanner]

        # Admin sees player, normal enemy doesn't
        admin_sees = admin.can_see_player(basic_game_engine.player, basic_game_engine.game_map)
        scanner_sees = scanner.can_see_player(basic_game_engine.player, basic_game_engine.game_map)

        assert bool(admin_sees), "Admin should see player"
        assert not scanner_sees, "Normal enemy should not see player in shadow"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
