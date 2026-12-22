#!/usr/bin/env python3
"""
Ascension Agent Tests - Verify all 20 ascension levels in headless gameplay.

Tests each ascension level's modifiers are correctly applied:
- Enemy stat modifications (HP, vision, damage)
- Player stat modifications (vision, RAM)
- Game mechanic changes (trace, heat, alerts)
- Level generation effects (enemy counts, nodes)

Each test spawns real enemies or uses real gameplay to verify the
ascension modifiers are working as intended.
"""

import pytest

from rsp.core.config import GameBalance
from rsp.entities.base import EnemyState, Position
from rsp.entities.characters import Enemy
from rsp.systems.ascension import calculate_ascension_modifiers
from tests.test_agent import GameTestAgent

# One seed is enough for generation checks: counts are deterministic per seed
GEN_SEED = 10

# Base enemy stats from game_content.json for reference
BASE_ENEMY_STATS = {
    "scanner": {"cpu": 35, "vision": 5, "damage": 0},
    "patrol": {"cpu": 40, "vision": 4, "damage": 10},
    "bot": {"cpu": 25, "vision": 3, "damage": 8},
    "firewall": {"cpu": 80, "vision": 3, "damage": 5},
    "hunter": {"cpu": 50, "vision": 6, "damage": 15},
    "virus": {"cpu": 35, "vision": 4, "damage": 0},
    "inhibitor": {"cpu": 30, "vision": 4, "damage": 0},
    "admin": {"cpu": 250, "vision": 8, "damage": 45},
}


class AscensionTestAgent(GameTestAgent):
    """
    Agent specialized for testing ascension modifiers.

    Extends GameTestAgent with methods specific to verifying
    ascension effects on enemies, player, and game mechanics.
    """

    def __init__(self, seed: int | None = None, ascension_level: int = 0):
        """
        Initialize agent at specified ascension level.

        Args:
            seed: Random seed for deterministic testing
            ascension_level: Ascension level to test (0-20)
        """
        super().__init__(seed=seed, level=1, ascension_level=ascension_level)
        self.ascension_level = ascension_level
        self.mods = calculate_ascension_modifiers(ascension_level)

    def spawn_test_enemy(self, enemy_type: str, offset_x: int = 5, offset_y: int = 0) -> Enemy:
        """
        Spawn an enemy near player with ascension modifiers applied.

        Args:
            enemy_type: Type of enemy to spawn
            offset_x: X offset from player position
            offset_y: Y offset from player position

        Returns:
            The spawned enemy with ascension modifiers applied
        """
        # Find a valid spawn position (not a wall)
        base_x = self.player.x + offset_x
        base_y = self.player.y + offset_y

        # Search for valid position if the target is blocked
        for dx in range(10):
            for dy in range(-5, 6):
                test_x = base_x + dx
                test_y = base_y + dy
                if (test_x, test_y) not in self.game_map.walls:
                    enemy = Enemy(Position(test_x, test_y), enemy_type)
                    enemy.apply_ascension_modifiers(self.mods)
                    self.engine.enemies.append(enemy)
                    return enemy

        # Fallback: spawn at player offset (might fail if wall)
        enemy = Enemy(Position(base_x, base_y), enemy_type)
        enemy.apply_ascension_modifiers(self.mods)
        self.engine.enemies.append(enemy)
        return enemy

    def count_level_enemies(self) -> int:
        """Count total enemies on current level."""
        return len(self.enemies)

    def get_player_vision_range(self) -> int:
        """Player's real vision range (includes the A10 override)."""
        return self.player.get_vision_range()


class TestAscensionLevel0:
    """Test base game (Ascension 0) - no modifiers."""

    def test_a0_enemy_stats_unchanged(self):
        """A0: Enemy stats should match base values."""
        agent = AscensionTestAgent(seed=42, ascension_level=0)

        for enemy_type, base_stats in BASE_ENEMY_STATS.items():
            enemy = agent.spawn_test_enemy(enemy_type)
            assert enemy.cpu == base_stats["cpu"], f"{enemy_type} HP should be {base_stats['cpu']}"
            assert enemy.max_cpu == base_stats["cpu"]
            assert enemy.vision_range == base_stats["vision"], f"{enemy_type} vision unchanged"
            assert enemy.damage_multiplier == 1.0, f"{enemy_type} damage multiplier should be 1.0"

    def test_a0_player_stats_default(self):
        """A0: Player stats should be default values."""
        agent = AscensionTestAgent(seed=42, ascension_level=0)

        assert agent.player.ram_total == 8, "Default RAM is 8"
        assert agent.get_player_vision_range() == 15, "Default vision is 15"


class TestAscensionLevel1:
    """Test A1: Scanner vision +1."""

    def test_a1_scanner_vision_bonus(self):
        """A1: Scanners should have +1 vision (5 -> 6)."""
        agent = AscensionTestAgent(seed=42, ascension_level=1)

        scanner = agent.spawn_test_enemy("scanner")
        assert scanner.vision_range == 6, "Scanner vision should be 5 + 1 = 6"

    def test_a1_other_enemies_unchanged(self):
        """A1: Non-scanner enemies should have unchanged vision."""
        agent = AscensionTestAgent(seed=42, ascension_level=1)

        patrol = agent.spawn_test_enemy("patrol")
        assert patrol.vision_range == 4, "Patrol vision unchanged at A1"

        hunter = agent.spawn_test_enemy("hunter")
        assert hunter.vision_range == 6, "Hunter vision unchanged at A1"


class TestAscensionLevel2:
    """Test A2: Enemy HP +10."""

    def test_a2_enemy_hp_bonus(self):
        """A2: All enemies should have +10 HP."""
        agent = AscensionTestAgent(seed=42, ascension_level=2)

        for enemy_type, base_stats in BASE_ENEMY_STATS.items():
            enemy = agent.spawn_test_enemy(enemy_type)
            expected_hp = base_stats["cpu"] + 10
            assert (
                enemy.cpu == expected_hp
            ), f"{enemy_type} HP: {base_stats['cpu']} + 10 = {expected_hp}"
            assert enemy.max_cpu == expected_hp

    def test_a2_cumulative_with_a1(self):
        """A2: Should include A1 scanner vision bonus (cumulative)."""
        agent = AscensionTestAgent(seed=42, ascension_level=2)

        scanner = agent.spawn_test_enemy("scanner")
        assert scanner.cpu == 45, "Scanner HP: 35 + 10 = 45"
        assert scanner.vision_range == 6, "Scanner still has A1 vision bonus"


class TestAscensionLevel3:
    """Test A3: Trace gain multiplier 2.0x."""

    def test_a3_gameplay_trace_accumulation(self):
        """A3: The periodic background trace tick adds exactly 2x the A0 amount."""
        gains = {}
        for level in (0, 3):
            agent = AscensionTestAgent(seed=100, ascension_level=level)
            agent.player.trace_level = 10.0
            # Background trace ticks when the turn is a multiple of the interval
            agent.engine.game_state.turn = GameBalance.TRACE_INCREASE_INTERVAL
            agent.engine.turn_processor._process_trace_increase(agent.player)
            gains[level] = agent.player.trace_level - 10.0

        assert gains[0] > 0
        assert gains[3] == pytest.approx(gains[0] * 2.0)


class TestAscensionLevel4:
    """Test A4: Enemy damage multiplier 1.2x."""

    def test_a4_damage_multiplier(self):
        """A4: Enemy damage multiplier should be 1.2."""
        agent = AscensionTestAgent(seed=42, ascension_level=4)

        patrol = agent.spawn_test_enemy("patrol")
        assert patrol.damage_multiplier == 1.2, "Patrol damage multiplier should be 1.2"

        hunter = agent.spawn_test_enemy("hunter")
        assert hunter.damage_multiplier == 1.2, "Hunter damage multiplier should be 1.2"

    def test_a4_enemy_deals_more_damage_to_player(self):
        """A4: Enemy attacks should deal 1.2x damage to player."""
        # Patrol base damage is 10, at A4 it should be 12
        agent = AscensionTestAgent(seed=42, ascension_level=4)

        # Clear existing enemies and spawn a patrol adjacent to player
        agent.engine.enemies.clear()
        patrol = agent.spawn_test_enemy("patrol", offset_x=1, offset_y=0)

        # Make patrol hostile so it attacks
        patrol.state = EnemyState.HOSTILE
        patrol.last_seen_player = agent.player.position

        # Record initial HP
        initial_hp = agent.player.cpu

        # Have patrol attack player
        damage = patrol.attack_player(agent.player, agent.engine)

        # At A4, patrol deals 10 * 1.2 = 12 damage
        expected_damage = int(10 * 1.2)
        assert (
            damage == expected_damage
        ), f"Patrol at A4 should deal {expected_damage} damage, got {damage}"
        assert agent.player.cpu == initial_hp - expected_damage

    def test_a4_cumulative_modifiers(self):
        """A4: Should include all previous modifiers (A1-A3)."""
        agent = AscensionTestAgent(seed=42, ascension_level=4)

        scanner = agent.spawn_test_enemy("scanner")
        assert scanner.vision_range == 6, "A1: Scanner vision +1"
        assert scanner.cpu == 45, "A2: Enemy HP +10"
        assert agent.mods.trace_gain_multiplier == 2.0, "A3: Trace multiplier"
        assert scanner.damage_multiplier == 1.2, "A4: Damage multiplier"


class TestAscensionLevel5:
    """Test A5: All enemy vision +1."""

    def test_a5_all_enemy_vision_bonus(self):
        """A5: All enemies should have +1 vision."""
        agent = AscensionTestAgent(seed=42, ascension_level=5)

        for enemy_type, base_stats in BASE_ENEMY_STATS.items():
            enemy = agent.spawn_test_enemy(enemy_type)
            # A1 adds +1 to scanner, A5 adds +1 to all
            if enemy_type == "scanner":
                expected_vision = base_stats["vision"] + 2  # A1 + A5
            else:
                expected_vision = base_stats["vision"] + 1  # A5 only
            assert (
                enemy.vision_range == expected_vision
            ), f"{enemy_type} vision: {base_stats['vision']} + bonus = {expected_vision}"


class TestAscensionLevel6:
    """Test A6: Blind spot reduction per floor."""

    def test_a6_fewer_blind_spots_on_level(self):
        """A6: Same seed generates strictly fewer blind spots than A0."""
        agent_a0 = AscensionTestAgent(seed=GEN_SEED, ascension_level=0)
        agent_a6 = AscensionTestAgent(seed=GEN_SEED, ascension_level=6)

        a0_count = len(agent_a0.game_map.blind_spots)
        a6_count = len(agent_a6.game_map.blind_spots)
        assert a0_count > 0
        assert a6_count < a0_count, f"A6 blind spots ({a6_count}) should be < A0 ({a0_count})"


class TestAscensionLevel7:
    """Test A7: Hostile trace bonus +0.2."""

    def test_a7_hostile_enemy_increases_trace_more(self):
        """A7: Being spotted (alert -> hostile) adds 0.2 more trace than at A0."""
        gains = {}
        for level in (0, 7):
            agent = AscensionTestAgent(seed=42, ascension_level=level)
            agent.player.trace_level = 10.0
            turn_manager = agent.engine.game_session.turn_manager
            turn_manager._increase_trace(None, "trace_alert_to_hostile")
            gains[level] = agent.player.trace_level - 10.0

        assert gains[0] > 0
        assert gains[7] == pytest.approx(gains[0] + 0.2)


class TestAscensionLevel8:
    """Test A8: Heat reduction override to 1."""

    def test_a8_heat_cools_slower_in_gameplay(self):
        """A8: Heat should cool at rate 1 instead of 2 per turn."""
        # A0: Heat cools at rate 2 per turn
        agent_a0 = AscensionTestAgent(seed=42, ascension_level=0)
        agent_a0.player.heat = 20
        initial_heat_a0 = agent_a0.player.heat

        # Move to ensure not on cooling node, then wait
        agent_a0.move_player(0, 0)  # No-op to process turn
        heat_after_a0 = agent_a0.player.heat
        reduction_a0 = initial_heat_a0 - heat_after_a0

        # A8: Heat cools at rate 1 per turn
        agent_a8 = AscensionTestAgent(seed=42, ascension_level=8)
        agent_a8.player.heat = 20
        initial_heat_a8 = agent_a8.player.heat

        agent_a8.move_player(0, 0)  # No-op to process turn
        heat_after_a8 = agent_a8.player.heat
        reduction_a8 = initial_heat_a8 - heat_after_a8

        # A8 should cool slower (1 vs 2)
        assert (
            reduction_a8 < reduction_a0
        ), f"A8 heat reduction ({reduction_a8}) should be less than A0 ({reduction_a0})"


class TestAscensionLevel9:
    """Test A9: Enemy count +5 per floor."""

    def test_a9_more_enemies_on_level(self):
        """A9: Same seed generates exactly 5 more enemies than A0."""
        agent_a0 = AscensionTestAgent(seed=GEN_SEED, ascension_level=0)
        agent_a9 = AscensionTestAgent(seed=GEN_SEED, ascension_level=9)

        assert agent_a9.count_level_enemies() == agent_a0.count_level_enemies() + 5


class TestAscensionLevel11:
    """Test A11: Code reduction per floor."""

    def test_a11_fewer_code_hacks_on_level(self):
        """A11: Same seed generates 2 fewer code hacks than A0 (minimum 3)."""
        agent_a0 = AscensionTestAgent(seed=GEN_SEED, ascension_level=0)
        agent_a11 = AscensionTestAgent(seed=GEN_SEED, ascension_level=11)

        a0_codes = len(agent_a0.game_map.code_hacks)
        assert len(agent_a11.game_map.code_hacks) == max(3, a0_codes - 2)


class TestAscensionLevel14:
    """Test A14: Starting RAM override to 6."""

    def test_a14_starting_ram_override(self):
        """A14: Player starting RAM should be 6 instead of 8."""
        agent = AscensionTestAgent(seed=42, ascension_level=14)

        assert agent.mods.starting_ram_override == 6
        assert agent.player.ram_total == 6, "Player RAM should be 6"


class TestAscensionLevel17:
    """Test A17: Melee heat bonus +5."""

    def test_a17_bump_attack_generates_extra_heat(self):
        """A17: Bump attacks should generate +5 heat (melee bonus).

        Heat calculation:
        - Base bump attack: 8 heat
        - A17 melee bonus: +5 heat
        - Turn processing: -2 (normal) or -1 (A8+)

        A0:  8 - 2 = 6 heat after turn
        A17: 13 - 1 = 12 heat after turn (includes A8 heat reduction override)

        Net difference accounting for both modifiers: +6 heat
        """
        # A0: Bump attack generates 8 base heat - 2 reduction = 6
        agent_a0 = AscensionTestAgent(seed=42, ascension_level=0)
        agent_a0.player.heat = 0

        # Spawn enemy adjacent to player
        bot_a0 = agent_a0.spawn_test_enemy("bot", offset_x=1, offset_y=0)
        bot_x, bot_y = bot_a0.x, bot_a0.y

        # Move into enemy to bump attack
        agent_a0.move_player(bot_x - agent_a0.player.x, bot_y - agent_a0.player.y)
        heat_a0 = agent_a0.player.heat

        # A17: 8 + 5 melee bonus = 13, then -1 (A8 override) = 12
        agent_a17 = AscensionTestAgent(seed=42, ascension_level=17)
        agent_a17.player.heat = 0

        bot_a17 = agent_a17.spawn_test_enemy("bot", offset_x=1, offset_y=0)
        bot_x17, bot_y17 = bot_a17.x, bot_a17.y

        agent_a17.move_player(bot_x17 - agent_a17.player.x, bot_y17 - agent_a17.player.y)
        heat_a17 = agent_a17.player.heat

        # A17 should have significantly more heat than A0
        # +5 from melee bonus, +1 from slower cooling (A8) = +6 total
        assert (
            heat_a17 > heat_a0
        ), f"A17 bump attack heat ({heat_a17}) should be higher than A0 ({heat_a0})"
        # The exact difference is 6: +5 melee bonus, +1 from A8 heat reduction override
        expected_diff = 5 + 1  # melee_bonus + (normal_reduction - a8_reduction)
        actual_diff = heat_a17 - heat_a0
        assert actual_diff == expected_diff, (
            f"A17 heat difference ({actual_diff}) should be {expected_diff} "
            f"(5 melee + 1 slower cooling)"
        )


class TestAscensionLevel18:
    """Test A18: Upgrade reduction per floor."""

    def test_a18_fewer_upgrades_on_level(self):
        """A18: Same seed generates one fewer permanent upgrade than A0."""
        agent_a0 = AscensionTestAgent(seed=GEN_SEED, ascension_level=0)
        agent_a18 = AscensionTestAgent(seed=GEN_SEED, ascension_level=18)

        a0_upgrades = len(agent_a0.game_map.permanent_upgrades)
        assert a0_upgrades > 0
        assert len(agent_a18.game_map.permanent_upgrades) == a0_upgrades - 1


class TestAscensionLevel19:
    """Test A19: Node reduction per floor."""

    def test_a19_fewer_nodes_on_level(self):
        """A19: One fewer CPU, ghost and cooling node than at A18 (same seed)."""

        def node_counts(agent):
            game_map = agent.game_map
            return (
                len(game_map.cpu_recovery_nodes),
                len(game_map.ghost_nodes),
                len(game_map.cooling_nodes),
            )

        # Compare against A18 so only the A19 modifier differs
        a18 = node_counts(AscensionTestAgent(seed=GEN_SEED, ascension_level=18))
        a19 = node_counts(AscensionTestAgent(seed=GEN_SEED, ascension_level=19))

        assert all(count > 0 for count in a18)
        assert a19 == tuple(count - 1 for count in a18)


class TestAscensionCumulative:
    """Test cumulative behavior across multiple levels."""

    def test_a20_enemy_stats_fully_modified(self):
        """A20: Enemies should have all stat modifications applied."""
        agent = AscensionTestAgent(seed=42, ascension_level=20)

        # Test hunter at A20
        hunter = agent.spawn_test_enemy("hunter")
        assert hunter.cpu == 60, "Hunter HP: 50 + 10 (A2) = 60"
        assert hunter.vision_range == 7, "Hunter vision: 6 + 1 (A5) = 7"
        assert hunter.damage_multiplier == 1.2, "Hunter damage x1.2 (A4)"

        # Test scanner at A20
        scanner = agent.spawn_test_enemy("scanner")
        assert scanner.cpu == 45, "Scanner HP: 35 + 10 (A2) = 45"
        assert scanner.vision_range == 7, "Scanner vision: 5 + 1 (A1) + 1 (A5) = 7"

    def test_a20_player_stats_fully_modified(self):
        """A20: Player should have all stat modifications applied."""
        agent = AscensionTestAgent(seed=42, ascension_level=20)

        assert agent.player.ram_total == 6, "Player RAM: 6 (A14)"
        assert agent.get_player_vision_range() == 12, "Player vision: 12 (A10)"


class TestAscensionGameplay:
    """Integration tests verifying ascension affects actual gameplay."""

    def test_enemy_harder_to_kill_at_higher_ascension(self):
        """Higher ascension enemies should take more damage to kill."""
        # A0: Hunter has 50 HP
        agent_a0 = AscensionTestAgent(seed=42, ascension_level=0)
        hunter_a0 = agent_a0.spawn_test_enemy("hunter")
        initial_hp_a0 = hunter_a0.cpu

        # A20: Hunter has 60 HP (50 + 10)
        agent_a20 = AscensionTestAgent(seed=42, ascension_level=20)
        hunter_a20 = agent_a20.spawn_test_enemy("hunter")
        initial_hp_a20 = hunter_a20.cpu

        assert (
            initial_hp_a20 > initial_hp_a0
        ), f"A20 hunter ({initial_hp_a20}) should have more HP than A0 ({initial_hp_a0})"

    def test_player_more_vulnerable_at_higher_ascension(self):
        """Player should be more vulnerable at higher ascension (less RAM, vision)."""
        agent_a0 = AscensionTestAgent(seed=42, ascension_level=0)
        agent_a20 = AscensionTestAgent(seed=42, ascension_level=20)

        assert agent_a20.player.ram_total < agent_a0.player.ram_total, "Less RAM at A20"
        assert (
            agent_a20.get_player_vision_range() < agent_a0.get_player_vision_range()
        ), "Less vision at A20"


class TestAscensionDetection:
    """Test that enemies can detect player differently at various ascension levels."""

    def test_scanner_detects_at_longer_range_a1(self):
        """A1: Scanner should have +1 vision range for detection."""
        agent_a0 = AscensionTestAgent(seed=42, ascension_level=0)
        agent_a1 = AscensionTestAgent(seed=42, ascension_level=1)

        scanner_a0 = agent_a0.spawn_test_enemy("scanner")
        scanner_a1 = agent_a1.spawn_test_enemy("scanner")

        assert (
            scanner_a1.vision_range > scanner_a0.vision_range
        ), f"A1 scanner vision ({scanner_a1.vision_range}) > A0 ({scanner_a0.vision_range})"

    def test_all_enemies_see_further_a5(self):
        """A5: All enemies should have +1 vision for detection."""
        agent_a4 = AscensionTestAgent(seed=42, ascension_level=4)
        agent_a5 = AscensionTestAgent(seed=42, ascension_level=5)

        # Test non-scanner enemy
        patrol_a4 = agent_a4.spawn_test_enemy("patrol")
        patrol_a5 = agent_a5.spawn_test_enemy("patrol")

        assert (
            patrol_a5.vision_range > patrol_a4.vision_range
        ), f"A5 patrol vision ({patrol_a5.vision_range}) > A4 ({patrol_a4.vision_range})"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
