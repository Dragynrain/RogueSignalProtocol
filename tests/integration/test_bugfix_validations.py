"""
Integration tests to validate critical bug fixes.

These tests verify fixes for:
- CPU overflow prevention after node restoration
- Death handler idempotency (calling check_death multiple times is safe)
- Color fallback safety (invalid UI colors don't crash game)
- Error message logging (full errors logged, not truncated)
"""

import pytest

from rsp.core.config import GameSettings
from rsp.entities.base import Position
from rsp.level.map import RestoreNode


class TestCPUOverflowPrevention:
    """Test that CPU never exceeds max_cpu after node restoration."""

    def test_cpu_capped_after_node_restoration(self, basic_game_engine):
        """Verify CPU is capped to max_cpu when restored via CPU node."""
        engine = basic_game_engine

        # Set player to near-full CPU
        engine.player.max_cpu = 100
        engine.player.cpu = 95

        # Create a CPU node at player position with large capacity
        # RestoreNode args: node_type, total_capacity, used_capacity
        player_pos = (engine.player.x, engine.player.y)
        node = RestoreNode(node_type="cpu", total_capacity=50, used_capacity=0)
        engine.game_map.cpu_recovery_nodes[player_pos] = node

        # Track initial CPU
        initial_cpu = engine.player.cpu

        # Process turn (should use node)
        engine.last_node_position = None  # Ensure sound triggers
        engine._process_special_tiles()

        # CPU should be capped at max_cpu, not exceed it
        assert engine.player.cpu <= engine.player.max_cpu
        assert engine.player.cpu == 100  # Should be exactly max

    def test_cpu_restored_correctly_when_needed(self, basic_game_engine):
        """Verify CPU is restored by correct amount when below max."""
        engine = basic_game_engine

        # Set player to low CPU
        engine.player.max_cpu = 100
        engine.player.cpu = 50

        # Create a CPU node at player position
        # RestoreNode args: node_type, total_capacity, used_capacity
        player_pos = (engine.player.x, engine.player.y)
        node = RestoreNode(node_type="cpu", total_capacity=100, used_capacity=0)
        engine.game_map.cpu_recovery_nodes[player_pos] = node

        # Process turn
        engine.last_node_position = None
        engine._process_special_tiles()

        # One visit restores CPU_RECOVERY_AMOUNT (well below max here)
        from rsp.core.config import GameBalance

        assert engine.player.cpu == 50 + GameBalance.CPU_RECOVERY_AMOUNT


class TestDeathHandlerIdempotency:
    """Test that death handler can be called multiple times safely."""

    def test_check_death_safe_after_healing_impossible_scenario(self, basic_game_engine):
        """Verify handled flag prevents re-handling even if CPU restored (edge case)."""
        engine = basic_game_engine
        handler = engine.death_handler

        # Kill player and handle death
        engine.player.cpu = 0
        handler.check_death("combat")
        assert handler._handled is True

        # Hypothetically restore CPU (shouldn't happen in real game)
        engine.player.cpu = 50

        # check_death should still return True because already handled
        result = handler.check_death("unknown")
        assert result is True

    def test_reset_clears_handled_flag(self, basic_game_engine):
        """Verify reset() clears the handled flag for new game."""
        engine = basic_game_engine
        handler = engine.death_handler

        # Handle a death
        engine.player.cpu = 0
        handler.check_death("combat")
        assert handler._handled is True

        # Reset for new game
        handler.reset()
        assert handler._handled is False
        assert handler._death_event is None


class TestColorFailFast:
    """Test that invalid colors fail fast with clear errors."""

    def test_invalid_ui_color_raises_keyerror(self):
        """Verify invalid UI color raises KeyError (fail-fast, no silent fallback)."""
        settings = GameSettings()

        # Set invalid UI color
        settings.ui_color = "nonexistent_color"

        # Should raise KeyError - config is broken, don't silently degrade
        with pytest.raises(KeyError):
            settings.get_ui_color_rgb()

    def test_valid_ui_color_works(self):
        """Verify valid UI colors return correct values."""
        settings = GameSettings()

        # Set valid UI color
        settings.ui_color = "cyan"

        color = settings.get_ui_color_rgb()

        assert isinstance(color, tuple)
        assert len(color) == 3

    def test_all_valid_ui_colors_work(self):
        """Verify all documented UI colors are valid."""
        settings = GameSettings()
        valid_colors = [
            "cyan",
            "purple",
            "magenta",
            "golden",
            "crimson",
            "azure",
            "emerald",
            "ivory",
        ]

        for color_name in valid_colors:
            settings.ui_color = color_name
            color = settings.get_ui_color_rgb()
            assert isinstance(color, tuple), f"Color {color_name} should return tuple"
            assert len(color) == 3, f"Color {color_name} should have 3 components"


class TestDeathEventCapture:
    """Test that death events capture correct information."""

    def test_death_event_captures_player_state(self, basic_game_engine):
        """Verify death event captures player state at death."""
        engine = basic_game_engine
        handler = engine.death_handler

        # Set specific state before death
        engine.player.cpu = 0
        engine.player.heat = 75
        engine.player.trace_level = 50.0
        engine.player.temporary_effects["virus_turns"] = 3

        handler.check_death("overheat")

        event = handler.death_event
        assert event is not None
        assert event.final_heat == 75
        assert event.final_trace == 50.0
        assert event.virus_turns == 3


class TestVictoryTakesPrecedence:
    """Test that victory prevents death handling."""

    def test_victory_prevents_death_processing(self, basic_game_engine):
        """Verify death is not processed if victory already achieved."""
        engine = basic_game_engine
        handler = engine.death_handler

        # Achieve victory first
        engine.game_state.show_victory_screen = True

        # Kill player
        engine.player.cpu = 0

        # check_death should return True but not process death
        result = handler.check_death("combat")

        assert result is True  # Player is "dead"
        assert handler._handled is False  # But death not handled (victory takes precedence)


class TestEnemyStateTransitions:
    """Test enemy state transitions and queue invalidation."""

    def test_make_hostile_clears_move_queue(self, basic_game_engine):
        """Verify make_hostile clears movement queue on state change."""
        engine = basic_game_engine
        from rsp.entities.base import EnemyState, Position

        # Get an enemy and give it a movement queue
        enemy = engine.enemies[0]
        enemy.state = EnemyState.UNAWARE
        enemy.move_queue = [Position(5, 5), Position(6, 6), Position(7, 7)]

        # Make hostile should clear the queue
        enemy.make_hostile(engine.player.position)

        assert enemy.state == EnemyState.HOSTILE
        assert len(enemy.move_queue) == 0  # Queue should be cleared

    def test_make_hostile_idempotent(self, basic_game_engine):
        """Verify calling make_hostile twice doesn't clear queue the second time."""
        engine = basic_game_engine
        from rsp.entities.base import EnemyState, Position

        enemy = engine.enemies[0]
        enemy.state = EnemyState.HOSTILE
        enemy.move_queue = [Position(5, 5), Position(6, 6)]

        # Calling make_hostile when already hostile should NOT clear queue
        enemy.make_hostile(engine.player.position)

        assert len(enemy.move_queue) == 2  # Queue preserved

    def test_patrol_enemy_preserves_patrol_index(self, basic_game_engine):
        """Verify patrol enemies save patrol index before becoming hostile."""
        engine = basic_game_engine
        from rsp.entities.base import EnemyMovement, EnemyState, Position

        # Find or set up a patrol enemy
        enemy = engine.enemies[0]
        enemy.type_data.movement = EnemyMovement.PATROL
        enemy.patrol_points = [Position(10, 10), Position(20, 20), Position(30, 30)]
        enemy.patrol_index = 2
        enemy.state = EnemyState.UNAWARE

        # Make hostile
        enemy.make_hostile(engine.player.position)

        # Should preserve original patrol index for later restoration
        assert enemy.original_patrol_index == 2


def _inhibitor_next_to_player(engine):
    from tests.fixtures.real_game_data import create_real_enemy

    inhibitor = create_real_enemy("inhibitor", Position(engine.player.x + 1, engine.player.y))
    engine.enemies = [inhibitor]
    return inhibitor


class TestSpeedAndSlowdownMechanics:
    """Test speed boost and slowdown effect interactions."""

    def test_speed_boost_grants_extra_moves(self, basic_game_engine):
        """Verify the turn manager grants 2 bonus moves when speed boost is active."""
        engine = basic_game_engine
        engine.enemies = []
        engine.player.temporary_effects["speed_boost_turns"] = 3
        engine.player.speed_moves_remaining = 0

        engine.game_session.turn_manager.process_turn()

        assert engine.player.speed_moves_remaining == 2

    def test_inhibitor_cancels_speed_moves_this_turn(self, basic_game_engine):
        """Verify inhibitor attack immediately cancels this turn's speed moves."""
        engine = basic_game_engine
        engine.player.temporary_effects["speed_boost_turns"] = 5
        engine.player.speed_moves_remaining = 2

        _inhibitor_next_to_player(engine).attack_player(engine.player)

        assert engine.player.speed_moves_remaining == 0

    def test_slowdown_stacks_with_cap(self, basic_game_engine):
        """Verify repeated inhibitor slowdown stops at the cap."""
        engine = basic_game_engine
        from rsp.core.config import GameBalance

        engine.player.temporary_effects["speed_boost_turns"] = 0
        engine.player.temporary_effects["movement_slowed_turns"] = GameBalance.INHIBITOR_SLOWDOWN_CAP - 1

        _inhibitor_next_to_player(engine).attack_player(engine.player)

        assert (
            engine.player.temporary_effects["movement_slowed_turns"]
            == GameBalance.INHIBITOR_SLOWDOWN_CAP
        )


class TestInhibitorSpeedInteraction:
    """Test inhibitor slowdown interaction with speed boost."""

    def test_inhibitor_reduces_speed_boost_turns(self, basic_game_engine):
        """Verify inhibitor attack eats speed boost first, then slows."""
        engine = basic_game_engine
        from rsp.core.config import GameConfig

        engine.player.temporary_effects["speed_boost_turns"] = 5
        engine.player.temporary_effects["movement_slowed_turns"] = 0
        slow_turns = GameConfig._get_required("balance.inhibitor_slow_turns")

        _inhibitor_next_to_player(engine).attack_player(engine.player)

        effects = engine.player.temporary_effects
        assert effects["speed_boost_turns"] == max(0, 5 - slow_turns)
        assert effects["movement_slowed_turns"] == max(0, slow_turns - 5)

    def test_inhibitor_on_slowed_player_stacks_slowdown(self, basic_game_engine):
        """Verify inhibitor attack stacks slowdown on already-slowed player."""
        engine = basic_game_engine
        from rsp.core.config import GameBalance, GameConfig

        engine.player.temporary_effects["speed_boost_turns"] = 0
        engine.player.temporary_effects["movement_slowed_turns"] = 2
        slow_turns = GameConfig._get_required("balance.inhibitor_slow_turns")

        _inhibitor_next_to_player(engine).attack_player(engine.player)

        assert engine.player.temporary_effects["movement_slowed_turns"] == min(
            2 + slow_turns, GameBalance.INHIBITOR_SLOWDOWN_CAP
        )


class TestEnemyEliminationHelper:
    """Test the consolidated enemy elimination helper."""

    def test_elimination_grants_cpu_reward(self, basic_game_engine):
        """Verify enemy elimination grants CPU reward."""
        engine = basic_game_engine
        from rsp.core.config import GameBalance

        initial_cpu = engine.player.cpu
        enemy = engine.enemies[0]

        # Use the helper
        engine.handle_enemy_elimination(
            enemy=enemy,
            damage=50,
            was_stealth=False,
            from_blind_spot=False,
        )

        expected_cpu = min(
            engine.player.max_cpu, initial_cpu + GameBalance.ENEMY_ELIMINATION_CPU_REWARD
        )
        assert engine.player.cpu == expected_cpu

    def test_elimination_removes_enemy(self, basic_game_engine):
        """Verify enemy elimination removes enemy from game."""
        engine = basic_game_engine

        initial_count = len(engine.enemies)
        enemy = engine.enemies[0]
        enemy_id = enemy.id

        engine.handle_enemy_elimination(
            enemy=enemy,
            damage=50,
            was_stealth=False,
            from_blind_spot=False,
        )

        # Enemy should be removed
        assert len(engine.enemies) == initial_count - 1
        assert not any(e.id == enemy_id for e in engine.enemies)


class TestLogicBombOverheatWarning:
    """Test Logic Bomb friendly fire warning includes overheat damage."""

    @staticmethod
    def _warning_damage(engine, monkeypatch, heat):
        """Fire Logic Bomb at the player's own tile and return the damage the warning shows."""
        import rsp.ui.dialogue as dialogue_module
        from rsp.core.data import GameData

        shown = {}
        real_create = dialogue_module.create_friendly_fire_warning_dialogue

        def capture(**kwargs):
            shown.update(kwargs)
            return real_create(**kwargs)

        monkeypatch.setattr(dialogue_module, "create_friendly_fire_warning_dialogue", capture)

        engine.player.heat = heat
        engine.player.max_heat = 100
        engine.player.cpu = 100
        engine.friendly_fire_confirmed = False
        exploit = GameData.EXPLOITS["logic_bomb"]
        system = engine.exploit_system

        executed = system._execute_logic_bomb(exploit, engine.player.position)

        assert executed is False, "Unconfirmed friendly fire must stop and warn"
        base = system._calculate_exploit_damage(exploit.damage)
        overheat = max(0, heat + system._calculate_heat_cost(exploit) - 100)
        return shown["damage"], base, overheat

    def test_friendly_fire_warning_includes_overheat_damage(self, basic_game_engine, monkeypatch):
        """Bug: the warning showed only direct damage. It must add overheat damage."""
        shown, base, overheat = self._warning_damage(basic_game_engine, monkeypatch, heat=90)

        assert overheat > 0, "Test requires overheat condition"
        assert shown == base + overheat

    def test_no_overheat_shows_base_damage_only(self, basic_game_engine, monkeypatch):
        """Verify friendly fire warning shows only base damage when no overheat."""
        shown, base, overheat = self._warning_damage(basic_game_engine, monkeypatch, heat=10)

        assert overheat == 0
        assert shown == base


class TestMemoryLeakStateTransition:
    """Test Memory Leak exploit properly handles enemy state transitions."""

    def test_memory_leak_resets_hostile_to_unaware(self, basic_game_engine):
        """Memory Leak blinds enemies in range AND wipes their awareness (by design)."""
        engine = basic_game_engine
        from rsp.core.data import GameData
        from rsp.entities.base import EnemyState

        enemy = engine.enemies[0]
        enemy.state = EnemyState.HOSTILE
        enemy.last_seen_player = engine.player.position
        enemy.move_queue = [Position(5, 5), Position(6, 6)]
        engine.enemies = [enemy]

        assert engine.exploit_system._execute_memory_leak(enemy.position) is True

        assert enemy.state == EnemyState.UNAWARE
        assert enemy.last_seen_player is None
        assert enemy.blinded_turns == GameData.EXPLOITS["memory_leak"].effect_duration
        assert len(enemy.move_queue) == 0


class TestDenialOfServiceStacking:
    """Test Denial of Service stun duration stacking behavior."""

    def test_dos_stun_stacks_additively(self, basic_game_engine):
        """Two DoS hits stack their disable durations (intended design)."""
        engine = basic_game_engine
        from rsp.core.data import GameData

        exploit = GameData.EXPLOITS["denial_of_service"]
        enemy = engine.enemies[0]
        engine.enemies = [enemy]
        enemy.disabled_turns = 0

        engine.exploit_system._execute_denial_of_service(exploit, enemy.position)
        assert enemy.disabled_turns == exploit.effect_duration

        engine.exploit_system._execute_denial_of_service(exploit, enemy.position)
        assert enemy.disabled_turns == 2 * exploit.effect_duration

    def test_stunned_enemy_cannot_attack(self, basic_game_engine):
        """Verify stunned enemies cannot attack the player."""
        engine = basic_game_engine
        from rsp.entities.base import EnemyState

        enemy = engine.enemies[0]
        enemy.state = EnemyState.HOSTILE
        enemy.disabled_turns = 3

        # Stunned enemy should not be able to attack
        can_attack = enemy.can_attack_player(engine.player)

        assert can_attack is False

    def test_stunned_enemy_cannot_move(self, basic_game_engine):
        """Verify stunned enemies cannot move."""
        engine = basic_game_engine

        enemy = engine.enemies[0]
        initial_pos = Position(enemy.x, enemy.y)
        enemy.disabled_turns = 3

        # Try to move
        moved = enemy.move(engine.game_map, engine.player, engine)

        # Enemy should not move when stunned
        assert enemy.position == initial_pos
        assert moved is False

