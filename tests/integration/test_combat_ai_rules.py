"""
Core combat and enemy AI rules (root CLAUDE.md sections 5 and 10).

Each test here pins one rule that the rest of the suite left unchecked:
- Enemy move queue is invalidated on a blocked move and on a state change
- UNAWARE -> ALERT -> HOSTILE takes exactly one ALERT turn; ALERT decays after one unseen turn
- Alert chains use Chebyshev distance and stunned enemies cannot alert
- AoE exploits cover the full (2r+1)x(2r+1) square (Chebyshev corner)
- Decoy Swarm lures SEEK/RANDOM/PATROL enemies in radius and ignores STATIC ones
- Admin Avatar spawns once when trace reaches the maximum
- Cooling and ghost nodes use their configured strength
"""

import pytest

from rsp.core.config import GameBalance, GameConfig
from rsp.core.data import GameData
from rsp.entities.base import EnemyState, Position
from rsp.level.map import RestoreNode
from tests.fixtures.simple_fixtures import enemy_builder


def _turn_manager(engine):
    return engine.game_session.turn_manager


# ---------------------------------------------------------------------------
# Movement queue invalidation
# ---------------------------------------------------------------------------


class TestMoveQueueInvalidation:
    def test_blocked_first_move_clears_whole_queue(self, basic_game_engine):
        """A blocked next step throws away the rest of the plan too."""
        engine = basic_game_engine
        engine.player.position = Position(3, 3)
        mover = enemy_builder("bot", pos=(20, 20), state=EnemyState.HOSTILE)
        blocker = enemy_builder("scanner", pos=(21, 20))
        engine.enemies = [mover, blocker]
        mover.move_queue = [Position(21, 20), Position(22, 20), Position(23, 20)]

        moved = mover.move(engine.game_map, engine.player, engine)

        assert moved is False
        assert mover.position == Position(20, 20)
        assert mover.move_queue == []

    def test_state_change_clears_queue(self, basic_game_engine):
        """UNAWARE -> ALERT drops the old patrol plan."""
        engine = basic_game_engine
        enemy = enemy_builder("bot", pos=(20, 20), state=EnemyState.UNAWARE)
        enemy.move_queue = [Position(21, 20), Position(22, 20), Position(23, 20)]
        engine.enemies = [enemy]

        _turn_manager(engine)._update_enemy_state(enemy, True)

        assert enemy.state == EnemyState.ALERT
        assert enemy.move_queue == []

    def test_no_state_change_keeps_queue(self, basic_game_engine):
        """Control: an ALERT enemy that stays ALERT keeps its plan."""
        engine = basic_game_engine
        enemy = enemy_builder("bot", pos=(20, 20), state=EnemyState.ALERT)
        enemy.alert_timer = 2
        queue = [Position(21, 20), Position(22, 20), Position(23, 20)]
        enemy.move_queue = list(queue)
        engine.enemies = [enemy]

        _turn_manager(engine)._update_enemy_state(enemy, False)

        assert enemy.state == EnemyState.ALERT
        assert enemy.move_queue == queue


# ---------------------------------------------------------------------------
# Alert state machine
# ---------------------------------------------------------------------------


class TestAlertStateMachine:
    def test_first_sighting_gives_one_turn_alert(self, basic_game_engine):
        engine = basic_game_engine
        enemy = enemy_builder("bot", pos=(20, 20), state=EnemyState.UNAWARE)
        engine.enemies = [enemy]

        _turn_manager(engine)._update_enemy_state(enemy, True)

        assert enemy.state == EnemyState.ALERT
        assert enemy.alert_timer == 1
        assert enemy.last_seen_player == engine.player.position

    def test_second_sighting_turns_hostile(self, basic_game_engine):
        engine = basic_game_engine
        enemy = enemy_builder("bot", pos=(20, 20), state=EnemyState.UNAWARE)
        engine.enemies = [enemy]
        tm = _turn_manager(engine)

        tm._update_enemy_state(enemy, True)
        tm._update_enemy_state(enemy, True)

        assert enemy.state == EnemyState.HOSTILE

    def test_alert_decays_after_one_unseen_turn(self, basic_game_engine):
        """ALERT with no sighting returns to UNAWARE and restores the patrol waypoint."""
        engine = basic_game_engine
        enemy = enemy_builder(
            "patrol",
            pos=(20, 20),
            state=EnemyState.UNAWARE,
            patrol_points=[(20, 20), (25, 20), (25, 25)],
        )
        enemy.patrol_index = 2
        engine.enemies = [enemy]
        tm = _turn_manager(engine)

        tm._update_enemy_state(enemy, True)  # -> ALERT
        enemy.original_patrol_index = 1
        enemy.patrol_index = 0
        tm._update_enemy_state(enemy, False)

        assert enemy.state == EnemyState.UNAWARE
        assert enemy.patrol_index == 1

    @pytest.mark.parametrize(
        "roll,expected", [(0.1, EnemyState.UNAWARE), (0.9, EnemyState.HOSTILE)]
    )
    def test_hostile_loses_track_randomly(self, basic_game_engine, monkeypatch, roll, expected):
        import rsp.combat.turn_manager as tm_module

        engine = basic_game_engine
        enemy = enemy_builder("bot", pos=(20, 20), state=EnemyState.HOSTILE, last_seen=(5, 5))
        engine.enemies = [enemy]
        monkeypatch.setattr(tm_module.random, "random", lambda: roll)

        _turn_manager(engine)._update_enemy_state(enemy, False)

        assert enemy.state == expected
        if expected == EnemyState.UNAWARE:
            assert enemy.last_seen_player is None

    def test_admin_drops_to_alert_not_unaware(self, basic_game_engine, monkeypatch):
        import rsp.combat.turn_manager as tm_module

        engine = basic_game_engine
        admin = enemy_builder("admin", pos=(20, 20), state=EnemyState.HOSTILE, last_seen=(5, 5))
        engine.enemies = [admin]
        monkeypatch.setattr(tm_module.random, "random", lambda: 0.0)

        _turn_manager(engine)._update_enemy_state(admin, False)

        assert admin.state == EnemyState.ALERT
        assert admin.alert_timer == 1


# ---------------------------------------------------------------------------
# Alert chain
# ---------------------------------------------------------------------------


class TestAlertChain:
    def test_chain_uses_chebyshev_radius(self, basic_game_engine):
        engine = basic_game_engine
        r = GameConfig.NEARBY_ENEMY_ALERT_RADIUS
        source = enemy_builder("bot", pos=(5, 5), state=EnemyState.HOSTILE)
        corner = enemy_builder("bot", pos=(5 + r, 5 + r), state=EnemyState.UNAWARE)
        outside = enemy_builder("bot", pos=(5 + r + 1, 5), state=EnemyState.UNAWARE)
        engine.enemies = [source, corner, outside]

        _turn_manager(engine)._alert_nearby_enemies(source)

        assert corner.state == EnemyState.HOSTILE, "diagonal at radius is in range (diag = 1)"
        assert corner.last_seen_player == engine.player.position
        assert outside.state == EnemyState.UNAWARE

    @pytest.mark.parametrize(
        "disabled_turns,expected", [(3, EnemyState.UNAWARE), (0, EnemyState.HOSTILE)]
    )
    def test_stunned_enemy_cannot_alert(self, basic_game_engine, disabled_turns, expected):
        engine = basic_game_engine
        source = enemy_builder("bot", pos=(5, 5), state=EnemyState.HOSTILE)
        source.disabled_turns = disabled_turns
        neighbour = enemy_builder("bot", pos=(7, 5), state=EnemyState.UNAWARE)
        engine.enemies = [source, neighbour]

        _turn_manager(engine)._alert_nearby_enemies(source)

        assert neighbour.state == expected


# ---------------------------------------------------------------------------
# AoE exploits: Chebyshev corner
# ---------------------------------------------------------------------------


def _aoe_effect(engine, key, enemy):
    if key in ("system_crash", "denial_of_service"):
        return enemy.disabled_turns > 0 or enemy not in engine.enemies
    if key == "memory_leak":
        return enemy.blinded_turns > 0
    if key == "logic_bomb":
        return enemy.cpu < enemy.max_cpu or enemy not in engine.enemies
    raise AssertionError(key)


@pytest.mark.parametrize("key", ["system_crash", "logic_bomb", "denial_of_service", "memory_leak"])
def test_aoe_covers_chebyshev_corner(basic_game_engine, key):
    """Radius r hits the diagonal corner (r, r) but not (r + 1, 0)."""
    engine = basic_game_engine
    exploit = GameData.EXPLOITS[key]
    r = exploit.effect_radius
    es = engine.exploit_system

    if key == "system_crash":
        engine.player.position = Position(10, 10)
        engine.player.cpu = engine.player.max_cpu
        engine.system_crash_confirmed = True
        center = engine.player.position
    else:
        engine.player.position = Position(2, 2)
        center = Position(15, 15)

    corner = enemy_builder("firewall", pos=(center.x + r, center.y + r))
    outside = enemy_builder("firewall", pos=(center.x + r + 1, center.y))
    corner.cpu = corner.max_cpu
    outside.cpu = outside.max_cpu
    engine.enemies = [corner, outside]

    handler = es.exploit_handlers[key]
    assert handler(exploit, center) is True

    assert _aoe_effect(engine, key, corner), f"{key}: corner at grid distance {r} not hit"
    assert not _aoe_effect(engine, key, outside), f"{key}: enemy at distance {r + 1} hit"


# ---------------------------------------------------------------------------
# Decoy Swarm
# ---------------------------------------------------------------------------


class TestDecoySwarm:
    def test_decoy_lures_mobile_enemies_and_ignores_static(self, basic_game_engine, monkeypatch):
        engine = basic_game_engine
        exploit = GameData.EXPLOITS["decoy_swarm"]
        r = exploit.effect_radius
        monkeypatch.setattr(engine, "maybe_process_turn", lambda: None)

        engine.player.position = Position(2, 2)
        engine.player.heat = 0
        target = Position(2 + exploit.range, 2)
        old_queue = [Position(1, 1), Position(1, 2), Position(1, 3)]

        patrol = enemy_builder(
            "patrol",
            pos=(target.x + r, target.y + r),  # Chebyshev corner of the radius
            state=EnemyState.UNAWARE,
            patrol_points=[(0, 0), (5, 0)],
            move_queue=list(old_queue),
        )
        patrol.patrol_index = 1
        roamer = enemy_builder(
            "bot",
            pos=(target.x, target.y + 1),
            state=EnemyState.UNAWARE,
            move_queue=list(old_queue),
        )
        static = enemy_builder(
            "scanner",
            pos=(target.x + 1, target.y),
            state=EnemyState.UNAWARE,
            move_queue=list(old_queue),
        )
        far = enemy_builder(
            "bot",
            pos=(target.x + r + 1, target.y),
            state=EnemyState.UNAWARE,
            move_queue=list(old_queue),
        )
        engine.enemies = [patrol, roamer, static, far]
        engine.player.inventory_manager.equipped_exploits = ["decoy_swarm"]

        assert engine.exploit_system.execute_exploit("decoy_swarm", target) is True

        assert patrol.state == EnemyState.ALERT
        assert patrol.alert_timer == exploit.alert_duration_patrol
        assert patrol.last_seen_player == target
        assert patrol.original_patrol_index == 1
        assert patrol.move_queue == []

        assert roamer.state == EnemyState.ALERT
        assert roamer.alert_timer == exploit.alert_duration_normal
        assert roamer.last_seen_player == target
        assert roamer.move_queue == []

        for untouched in (static, far):
            assert untouched.state == EnemyState.UNAWARE
            assert untouched.last_seen_player is None
            assert untouched.move_queue == old_queue


# ---------------------------------------------------------------------------
# Admin spawn
# ---------------------------------------------------------------------------


class TestAdminSpawn:
    def test_admin_spawns_once_at_max_trace(self, basic_game_engine):
        engine = basic_game_engine
        engine.enemies = []
        engine.admin_spawned = False
        engine.player.trace_level = GameConfig.MAX_TRACE_LEVEL

        engine.process_turn()

        admins = [e for e in engine.enemies if e.type == "admin"]
        assert len(admins) == 1
        assert admins[0].state == EnemyState.HOSTILE
        assert engine.admin_spawned is True

        engine.process_turn()
        assert len([e for e in engine.enemies if e.type == "admin"]) == 1

    def test_no_admin_below_max_trace(self, basic_game_engine):
        engine = basic_game_engine
        engine.enemies = []
        engine.admin_spawned = False
        engine.player.trace_level = GameConfig.MAX_TRACE_LEVEL - 10

        _turn_manager(engine)._check_admin_spawn()

        assert not any(e.type == "admin" for e in engine.enemies)
        assert engine.admin_spawned is False

    def test_admin_falls_back_to_edge_of_vision_without_line_of_sight(
        self, basic_game_engine, monkeypatch
    ):
        """With no visible ideal tile, admin spawns just inside the player's vision range."""
        engine = basic_game_engine
        engine.enemies = []
        monkeypatch.setattr(engine.game_map, "has_line_of_sight", lambda a, b: False)
        import rsp.combat.turn_manager as tm_module

        tm_module.random.seed(1234)  # spawn search is random; keep the test deterministic

        pos = _turn_manager(engine)._find_admin_spawn_position()

        assert pos is not None
        assert engine.game_map.is_valid_position(pos)
        assert pos.distance_to(engine.player.position) <= engine.player.get_vision_range()


# ---------------------------------------------------------------------------
# Enemy attacks during the turn
# ---------------------------------------------------------------------------


class TestEnemyAttackPhase:
    def test_adjacent_virus_infects_instead_of_damaging(self, basic_game_engine):
        engine = basic_game_engine
        engine.player.position = Position(20, 20)
        cpu_before = engine.player.cpu
        engine.player.temporary_effects["virus_turns"] = 0
        virus = enemy_builder("virus", pos=(21, 20), state=EnemyState.HOSTILE, last_seen=(20, 20))
        engine.enemies = [virus]

        _turn_manager(engine)._update_enemies()

        expected = min(
            GameConfig._get_required("balance.virus_increment_turns"),
            GameConfig._get_required("gameplay.virus_max_duration"),
        )
        assert engine.player.temporary_effects["virus_turns"] == expected
        assert engine.player.cpu == cpu_before
        assert any("infected you" in m.text for m in engine.message_log.messages)

    def test_adjacent_inhibitor_slows_instead_of_damaging(self, basic_game_engine):
        engine = basic_game_engine
        engine.player.position = Position(20, 20)
        cpu_before = engine.player.cpu
        engine.player.temporary_effects["speed_boost_turns"] = 0
        engine.player.temporary_effects["movement_slowed_turns"] = 0
        inhibitor = enemy_builder(
            "inhibitor", pos=(21, 20), state=EnemyState.HOSTILE, last_seen=(20, 20)
        )
        engine.enemies = [inhibitor]

        _turn_manager(engine)._update_enemies()

        expected = min(
            GameConfig._get_required("balance.inhibitor_slow_turns"),
            GameBalance.INHIBITOR_SLOWDOWN_CAP,
        )
        assert engine.player.temporary_effects["movement_slowed_turns"] == expected
        assert engine.player.cpu == cpu_before
        assert any("inhibited your movement" in m.text for m in engine.message_log.messages)


# ---------------------------------------------------------------------------
# Exploit targeting entry
# ---------------------------------------------------------------------------


def test_system_hop_enters_targeting_with_blind_spot_hint(basic_game_engine):
    engine = basic_game_engine
    engine.player.inventory_manager.equipped_exploits = ["system_hop"]

    assert engine.exploit_system.use_exploit("system_hop") is True

    assert engine.targeting_mode is True
    assert engine.targeting_exploit == "system_hop"
    assert engine.message_log.messages[-1].text == "Select a blind spot tile to hop to"


# ---------------------------------------------------------------------------
# Restore node strength comes from config
# ---------------------------------------------------------------------------


class TestNodeStrengthFromConfig:
    def _place(self, engine, attr, node_type):
        pos = (engine.player.x, engine.player.y)
        getattr(engine.game_map, attr).clear()
        node = RestoreNode(node_type=node_type, total_capacity=-1)
        getattr(engine.game_map, attr)[pos] = node
        return node

    @pytest.mark.parametrize("effect", [7, 33])
    def test_cooling_node_uses_configured_effect(self, basic_game_engine, monkeypatch, effect):
        engine = basic_game_engine
        monkeypatch.setattr(GameBalance, "COOLING_NODE_EFFECT", effect)
        self._place(engine, "cooling_nodes", "cooling")
        engine.player.heat = 60

        _turn_manager(engine)._process_special_tiles()

        assert engine.player.heat == 60 - effect

    @pytest.mark.parametrize("effect", [7.0, 33.0])
    def test_ghost_node_uses_configured_reduction(self, basic_game_engine, monkeypatch, effect):
        engine = basic_game_engine
        monkeypatch.setattr(GameBalance, "GHOST_NODE_DETECTION_REDUCTION_PERCENT", effect)
        self._place(engine, "ghost_nodes", "ghost")
        engine.player.trace_level = 60

        _turn_manager(engine)._process_special_tiles()

        assert engine.player.trace_level == 60 - int(effect)

    def test_limited_cooling_node_spends_capacity_and_depletes(self, basic_game_engine):
        engine = basic_game_engine
        pos = (engine.player.x, engine.player.y)
        engine.game_map.cooling_nodes.clear()
        node = RestoreNode(node_type="cooling", total_capacity=GameBalance.COOLING_NODE_EFFECT)
        engine.game_map.cooling_nodes[pos] = node
        engine.player.heat = 90
        tm = _turn_manager(engine)

        tm._process_special_tiles()
        assert engine.player.heat == 90 - GameBalance.COOLING_NODE_EFFECT
        assert node.depleted is True

        tm._process_special_tiles()
        assert engine.player.heat == 90 - GameBalance.COOLING_NODE_EFFECT
