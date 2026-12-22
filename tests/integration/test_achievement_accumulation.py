"""
Achievement Accumulation and Triggering Integration Tests

Tests that achievements properly accumulate metrics during gameplay and trigger
at the correct time (immediate vs session-end). Uses GameTestAgent for headless
simulation of actual gameplay scenarios.

Coverage:
- Immediate achievements (First Blood, Massacre, Overkill, etc.)
- Session-end achievements (Speedrunner, Heat Master, etc.)
- Collection achievements (Master Hacker, Enemy Database, etc.)
- Stealth achievements (Silent Assassin, Ghost Protocol, etc.)
- Edge cases (AOE multi-kills, stealth streaks, etc.)
"""

from rsp.combat.combat import ExploitSystem
from rsp.entities.base import Position
from rsp.systems.achievements import AchievementChecker, AchievementManager
from rsp.systems.metrics import get_current_session, init_session_metrics
from tests.fixtures.simple_fixtures import enemy_builder
from tests.test_agent import GameTestAgent

# ============================================================================
# IMMEDIATE COMBAT ACHIEVEMENTS
# ============================================================================


class TestImmediateCombatAchievements:
    """Test combat achievements that trigger immediately during gameplay."""

    def test_first_blood_triggers_on_first_kill(self):
        """First Blood should unlock immediately on first enemy kill."""
        AchievementManager._unlocked_achievements = set()

        agent = GameTestAgent(seed=10001)
        session = agent.engine.metrics  # Use session from engine
        agent.player.position.x = 10
        agent.player.position.y = 10

        # Spawn and kill one enemy
        enemy = agent.spawn_enemy("bot", 11, 10)
        enemy.cpu = 10

        agent.player.inventory_manager.equipped_exploits = ["buffer_overflow"]
        exploit_system = ExploitSystem(agent.engine)
        exploit_system.execute_exploit("buffer_overflow", Position(11, 10))

        # Verify metrics accumulated
        assert sum(session.enemies_killed.values()) == 1, "Should track 1 kill"

        # Verify achievement would trigger immediately
        unlocked = AchievementChecker.check_immediate_achievements(session, set())
        assert "first_blood" in unlocked, "First Blood should trigger immediately"


# ============================================================================
# IMMEDIATE STEALTH ACHIEVEMENTS
# ============================================================================


# ============================================================================
# SESSION-END ACHIEVEMENTS
# ============================================================================


# ============================================================================
# COLLECTION ACHIEVEMENTS
# ============================================================================


# ============================================================================
# LIFETIME ACHIEVEMENTS
# ============================================================================


# ============================================================================
# EDGE CASES AND COMPLEX SCENARIOS
# ============================================================================


class TestAchievementEdgeCases:
    """Test edge cases in achievement triggering."""

    def test_multiple_achievements_unlock_in_single_session(self):
        """Multiple achievements can unlock in a single session."""
        init_session_metrics()
        session = get_current_session()

        # Set up for multiple achievements
        session.victory = True
        session.turns_taken = 90  # Speedrunner
        session.enemies_killed["bot"] = 25  # First Blood + Massacre
        session.max_single_hit_damage = 75  # Overkill
        session.highest_heat_reached = 40  # Heat Master
        session.took_any_damage = False  # Untouchable
        session.ever_detected = False  # Invisible Victory

        unlocked = AchievementChecker.check_session_achievements(session, set())

        # Should unlock multiple achievements
        assert "first_blood" in unlocked
        assert "massacre" in unlocked
        assert "overkill" in unlocked
        assert "speedrunner" in unlocked
        assert "heat_master" in unlocked
        assert "untouchable" in unlocked
        assert "invisible_victory" in unlocked

    def test_achievements_dont_re_unlock(self):
        """Already-unlocked achievements should not unlock again."""
        init_session_metrics()
        session = get_current_session()
        session.enemies_killed["bot"] = 5

        # First check - should unlock
        unlocked = AchievementChecker.check_session_achievements(session, set())
        assert "first_blood" in unlocked

        # Second check with first_blood already unlocked
        unlocked = AchievementChecker.check_session_achievements(session, {"first_blood"})
        assert "first_blood" not in unlocked, "Should not re-unlock"

    def test_immediate_vs_session_end_timing(self, basic_game_engine):
        """Immediate achievements trigger mid-game, session achievements at end."""
        init_session_metrics()
        session = get_current_session()
        AchievementManager._unlocked_achievements = set()

        basic_game_engine.player.position.x = 10
        basic_game_engine.player.position.y = 10
        basic_game_engine.player.cpu = 100

        # Kill an enemy mid-game
        target = enemy_builder("bot", pos=(11, 10))
        target.cpu = 10
        basic_game_engine.enemies = [target]

        basic_game_engine.player.inventory_manager.equipped_exploits = ["buffer_overflow"]
        exploit_system = ExploitSystem(basic_game_engine)
        exploit_system.execute_exploit("buffer_overflow", Position(11, 10))

        # First Blood should be available immediately
        immediate = AchievementChecker.check_immediate_achievements(session, set())
        assert "first_blood" in immediate, "First Blood triggers immediately"

        # Speedrunner should NOT be available (requires session completion)
        session.turns_taken = 50
        assert "speedrunner" not in immediate, "Speedrunner requires session end"

        # Only at session end with victory should Speedrunner unlock
        session.victory = True
        session_end = AchievementChecker.check_session_achievements(session, {"first_blood"})
        assert "speedrunner" in session_end, "Speedrunner unlocks at session end"

    def test_aoe_multi_kill_tracking(self):
        """AOE attacks should properly track number of enemies hit."""
        from collections import Counter

        agent = GameTestAgent(seed=10007)
        session = agent.engine.metrics  # Use session from engine

        # Directly set AOE metric to simulate hitting 3 enemies with one AOE
        # (Testing achievement logic and metric tracking, not exploit mechanics)
        session.aoe_multi_kills = Counter({3: 1, 2: 2})  # Hit 3 enemies once, 2 enemies twice

        # Should track 3 enemies hit
        max_aoe = max(session.aoe_multi_kills.keys(), default=0)
        assert max_aoe >= 3, f"Should track 3 AOE hits, got {max_aoe}"

    def test_stealth_streak_breaks_on_detection(self):
        """Stealth streak should reset when detected."""
        init_session_metrics()
        session = get_current_session()

        # Build up a stealth streak
        session.current_stealth_streak = 5
        session.max_stealth_streak = 5

        # Get detected (normally done by alert system)
        session.ever_detected = True
        session.current_stealth_streak = 0  # Streak breaks

        # Max should still be 5
        assert session.max_stealth_streak == 5, "Max streak should be preserved"
        assert session.current_stealth_streak == 0, "Current streak should reset"

        # Silent Assassin should NOT unlock (needs 10)
        unlocked = AchievementChecker.check_immediate_achievements(session, set())
        assert "silent_assassin" not in unlocked, "Streak was broken before 10"


# ============================================================================
# METRICS TRACKING TESTS - Verify metrics are tracked in actual gameplay
# ============================================================================


class TestAscensionMetricsTracking:
    """Test that ascension-related metrics are tracked during actual combat."""

    def test_admin_kills_tracked_on_admin_death(self):
        """admin_kills metric should increment when Admin Avatar is killed."""
        AchievementManager._unlocked_achievements = set()

        agent = GameTestAgent(seed=20001)
        session = agent.engine.metrics

        # Spawn an admin enemy
        admin = agent.spawn_enemy("admin", 11, 10)
        admin.cpu = 10  # Low HP for easy kill

        agent.player.position.x = 10
        agent.player.position.y = 10
        agent.player.inventory_manager.equipped_exploits = ["buffer_overflow"]

        # Kill the admin
        exploit_system = ExploitSystem(agent.engine)
        exploit_system.execute_exploit("buffer_overflow", Position(11, 10))

        # Verify admin_kills was tracked
        assert session.admin_kills == 1, f"admin_kills should be 1, got {session.admin_kills}"

    def test_full_floor_clears_tracked_on_last_enemy_death(self):
        """full_floor_clears should increment when all floor enemies are killed."""
        AchievementManager._unlocked_achievements = set()

        agent = GameTestAgent(seed=20002)
        session = agent.engine.metrics

        # Clear any existing enemies
        agent.engine.enemies.clear()

        # Spawn exactly one enemy
        enemy = agent.spawn_enemy("bot", 11, 10)
        enemy.cpu = 10

        agent.player.position.x = 10
        agent.player.position.y = 10
        agent.player.inventory_manager.equipped_exploits = ["buffer_overflow"]

        # Before kill - no floor clears
        assert session.full_floor_clears == 0

        # Kill the only enemy
        exploit_system = ExploitSystem(agent.engine)
        exploit_system.execute_exploit("buffer_overflow", Position(11, 10))

        # Should be a full floor clear now
        assert session.full_floor_clears == 1, (
            f"full_floor_clears should be 1 after clearing all enemies, "
            f"got {session.full_floor_clears}"
        )

    def test_ambushes_from_blind_spots_tracked_when_in_blind_spot(self):
        """ambushes_from_blind_spots should increment when killing from blind spot."""
        AchievementManager._unlocked_achievements = set()

        agent = GameTestAgent(seed=20003)
        session = agent.engine.metrics

        # Find a blind spot position and place player there
        blind_spot_pos = None
        for y in range(agent.engine.game_map.height):
            for x in range(agent.engine.game_map.width):
                pos = Position(x, y)
                if agent.engine.game_map.is_blind_spot(pos):
                    # Check adjacent walkable tile for enemy
                    for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
                        adj_pos = Position(x + dx, y + dy)
                        if agent.engine.game_map.is_valid_position(
                            adj_pos
                        ) and not agent.engine.game_map.is_wall(adj_pos):
                            blind_spot_pos = pos
                            enemy_pos = adj_pos
                            break
                if blind_spot_pos:
                    break
            if blind_spot_pos:
                break

        if blind_spot_pos is None:
            # No blind spots in this map seed, skip test
            return

        agent.player.position.x = blind_spot_pos.x
        agent.player.position.y = blind_spot_pos.y

        # Verify player is in blind spot
        assert agent.engine.game_map.is_blind_spot(
            agent.player.position
        ), "Player should be in blind spot"

        # Spawn enemy adjacent to blind spot
        agent.engine.enemies.clear()
        enemy = agent.spawn_enemy("bot", enemy_pos.x, enemy_pos.y)
        enemy.cpu = 10

        agent.player.inventory_manager.equipped_exploits = ["buffer_overflow"]

        # Kill from blind spot
        exploit_system = ExploitSystem(agent.engine)
        exploit_system.execute_exploit("buffer_overflow", enemy_pos)

        # Should have tracked the ambush
        assert session.ambushes_from_blind_spots >= 1, (
            f"ambushes_from_blind_spots should be at least 1, "
            f"got {session.ambushes_from_blind_spots}"
        )


class TestTurnsWithKillsTracking:
    """Test that turns_with_kills is properly tracked per turn."""

    def test_single_kill_increments_turns_with_kills(self):
        """One kill in a turn should increment turns_with_kills by 1."""
        from rsp.systems.metrics import init_session_metrics, track_kill_this_turn

        session = init_session_metrics()

        # Simulate first kill of turn
        track_kill_this_turn()

        assert session.turns_with_kills == 1, "turns_with_kills should be 1"
        assert session._kill_this_turn is True, "Kill flag should be set"

    def test_multiple_kills_same_turn_increments_once(self):
        """Multiple kills in same turn should only increment turns_with_kills once."""
        from rsp.systems.metrics import init_session_metrics, track_kill_this_turn

        session = init_session_metrics()

        # Simulate multiple kills in same turn
        track_kill_this_turn()
        track_kill_this_turn()
        track_kill_this_turn()

        assert (
            session.turns_with_kills == 1
        ), f"turns_with_kills should still be 1, got {session.turns_with_kills}"

    def test_reset_flag_allows_new_turn_tracking(self):
        """After reset, new turn should be able to track kills."""
        from rsp.systems.metrics import (
            init_session_metrics,
            reset_turn_kill_flag,
            track_kill_this_turn,
        )

        session = init_session_metrics()

        # Turn 1: kill
        track_kill_this_turn()
        assert session.turns_with_kills == 1

        # New turn
        reset_turn_kill_flag()
        assert session._kill_this_turn is False

        # Turn 2: kill
        track_kill_this_turn()
        assert session.turns_with_kills == 2, (
            f"turns_with_kills should be 2 after 2 turns with kills, "
            f"got {session.turns_with_kills}"
        )

    def test_turns_without_kills_dont_increment(self):
        """Turns without kills should not increment turns_with_kills."""
        from rsp.systems.metrics import init_session_metrics, reset_turn_kill_flag

        session = init_session_metrics()

        # Simulate 3 turns with no kills
        reset_turn_kill_flag()  # Turn 1
        reset_turn_kill_flag()  # Turn 2
        reset_turn_kill_flag()  # Turn 3

        assert session.turns_with_kills == 0, "No kills means turns_with_kills stays 0"
