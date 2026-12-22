"""
Invariants of procedurally generated levels.

The maps are generated once per module (levels 1-3, 20 seeds each) and every
invariant is its own test over that shared set. This replaces the per-test seed
loops that used to generate about 500 maps for the same handful of checks.

Reachability uses an independent 8-way flood fill over the wall set, because the
player and enemies move diagonally. It does not call the generator's own
reachability check, so a broken check cannot hide a sealed level.
"""

import itertools

import pytest

from rsp.core.config import GameConfig
from rsp.entities.base import Position
from tests.test_agent import GameTestAgent

LEVELS = (1, 2, 3)
SEEDS = range(20)
SPAWN_ROOM = (2, 2, 8, 8)  # x, y, w, h of the fixed top-left spawn room
NEIGHBOURS_8 = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (dx, dy) != (0, 0)]


class GeneratedMap:
    """Snapshot of one generated level, taken right after generation."""

    def __init__(self, level: int, seed: int):
        agent = GameTestAgent(seed=seed)
        if level != 1:
            agent.engine.level = level
            agent.engine.game_session.generate_procedural_level()
        game_map = agent.game_map
        self.level = level
        self.seed = seed
        self.game_map = game_map
        self.walls = set(game_map.walls)
        self.player = (agent.player.x, agent.player.y)
        self.gateway = (game_map.gateway.x, game_map.gateway.y) if game_map.gateway else None
        self.enemies = [(e.type, (e.x, e.y)) for e in agent.enemies]
        self.specials = {
            "cooling_nodes": set(game_map.cooling_nodes),
            "cpu_nodes": set(game_map.cpu_recovery_nodes),
            "ghost_nodes": set(game_map.ghost_nodes),
            "code_hacks": set(game_map.code_hacks),
            "exploit_pickups": set(game_map.exploit_pickups),
            "permanent_upgrades": set(game_map.permanent_upgrades),
            "story_fragments": set(game_map.story_fragments),
        }
        self.reachable = flood_fill(self.walls, self.player)

    def __repr__(self):
        return f"level {self.level} seed {self.seed}"


def is_floor(walls, pos):
    x, y = pos
    return 0 <= x < GameConfig.MAP_WIDTH and 0 <= y < GameConfig.MAP_HEIGHT and pos not in walls


def flood_fill(walls, start):
    """All floor tiles reachable from start with 8-way moves."""
    if not is_floor(walls, start):
        return set()
    seen = {start}
    stack = [start]
    while stack:
        x, y = stack.pop()
        for dx, dy in NEIGHBOURS_8:
            nxt = (x + dx, y + dy)
            if nxt not in seen and is_floor(walls, nxt):
                seen.add(nxt)
                stack.append(nxt)
    return seen


@pytest.fixture(scope="module")
def maps(tmp_path_factory):
    """Generate the shared maps once per module (and once per xdist worker).

    The function-scoped file isolation in conftest does not cover module-scoped
    setup, and an earlier test on the same worker may have reset the file path
    globals, so this fixture points them at its own temporary folder while it
    builds the engines.
    """
    import rsp.core.file_paths as game_file_paths

    data_dir = tmp_path_factory.mktemp("generated_maps_data")
    for sub in ("saves", "logs", "metrics", "debug_exports"):
        (data_dir / sub).mkdir()
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(game_file_paths, "get_data_directory", lambda: data_dir)
        mp.setattr(game_file_paths, "_data_directory", data_dir)
        mp.setattr(game_file_paths, "_is_portable_mode", True)
        return [GeneratedMap(level, seed) for level in LEVELS for seed in SEEDS]


def _fail_list(maps, check):
    """Run check(m) on every map and collect the messages it returns."""
    failures = []
    for m in maps:
        failures.extend(f"{m}: {msg}" for msg in check(m))
    return failures


def test_every_level_has_player_and_gateway(maps):
    assert all(m.gateway is not None for m in maps)
    assert len(maps) == len(LEVELS) * len(SEEDS)


def test_player_spawns_on_floor_with_room_to_move(maps):
    def check(m):
        if not is_floor(m.walls, m.player):
            yield f"player in wall at {m.player}"
        px, py = m.player
        if not any(is_floor(m.walls, (px + dx, py + dy)) for dx, dy in NEIGHBOURS_8):
            yield f"player at {m.player} has no walkable neighbour"

    assert _fail_list(maps, check) == []


def test_gateway_on_floor_outside_spawn_room_and_far_from_player(maps):
    sx, sy, sw, sh = SPAWN_ROOM

    def check(m):
        if not is_floor(m.walls, m.gateway):
            yield f"gateway in wall at {m.gateway}"
        gx, gy = m.gateway
        if sx <= gx < sx + sw and sy <= gy < sy + sh:
            yield f"gateway {m.gateway} inside spawn room"
        if abs(gx - m.player[0]) + abs(gy - m.player[1]) < 10:
            yield f"gateway {m.gateway} too close to player {m.player}"

    assert _fail_list(maps, check) == []


def test_gateway_reachable_from_player(maps):
    def check(m):
        if m.gateway not in m.reachable:
            yield f"gateway {m.gateway} unreachable from {m.player}"

    assert _fail_list(maps, check) == []


def test_every_floor_tile_is_reachable(maps):
    """No sealed pockets: every floor tile can be walked to from spawn."""
    total = GameConfig.MAP_WIDTH * GameConfig.MAP_HEIGHT

    def check(m):
        floor_count = total - len(m.walls)
        if floor_count != len(m.reachable):
            yield f"{floor_count - len(m.reachable)} floor tiles unreachable"

    assert _fail_list(maps, check) == []


def test_every_item_node_and_enemy_is_reachable(maps):
    """Nothing may be generated inside a sealed pocket the player can never enter."""

    def check(m):
        for kind, positions in m.specials.items():
            for pos in sorted(positions):
                if pos not in m.reachable:
                    yield f"{kind} at {pos} unreachable"
        for enemy_type, pos in m.enemies:
            if pos not in m.reachable:
                yield f"{enemy_type} at {pos} unreachable"

    assert _fail_list(maps, check) == []


def test_enemies_on_floor_not_on_player_and_not_stacked(maps):
    def check(m):
        positions = [pos for _, pos in m.enemies]
        for enemy_type, pos in m.enemies:
            if not is_floor(m.walls, pos):
                yield f"{enemy_type} in wall at {pos}"
            if pos == m.player:
                yield f"{enemy_type} on player at {pos}"
        if len(positions) != len(set(positions)):
            yield "two enemies share a tile"

    assert _fail_list(maps, check) == []


def test_spawn_counts_match_network_config(maps):
    configs = GameConfig.get_network_configs()

    def check(m):
        expected = configs[m.level]
        actual = {key: len(m.specials[key]) for key in m.specials if key != "story_fragments"}
        actual["enemies"] = len(m.enemies)
        for key, count in actual.items():
            if count != expected[key]:
                yield f"{key}: expected {expected[key]}, got {count}"

    assert _fail_list(maps, check) == []


def test_specials_on_floor_and_never_share_a_tile(maps):
    def check(m):
        for kind, positions in m.specials.items():
            for pos in sorted(positions):
                if not is_floor(m.walls, pos):
                    yield f"{kind} in wall at {pos}"
        for (k1, s1), (k2, s2) in itertools.combinations(m.specials.items(), 2):
            if s1 & s2:
                yield f"{k1} and {k2} share {sorted(s1 & s2)}"
        for kind, positions in m.specials.items():
            if m.gateway in positions:
                yield f"gateway on {kind}"

    assert _fail_list(maps, check) == []


def test_resource_nodes_not_on_blind_spots_and_ghost_nodes_hide(maps):
    def check(m):
        for kind in ("cooling_nodes", "cpu_nodes"):
            for pos in sorted(m.specials[kind] & m.game_map.blind_spots):
                yield f"{kind} at {pos} is on a blind spot"
        for pos in sorted(m.specials["ghost_nodes"]):
            if not m.game_map.is_blind_spot(Position(*pos)):
                yield f"ghost node at {pos} does not act as a blind spot"

    assert _fail_list(maps, check) == []


def test_walkable_share_is_reasonable(maps):
    total = GameConfig.MAP_WIDTH * GameConfig.MAP_HEIGHT

    def check(m):
        share = 100 * (total - len(m.walls)) / total
        if not 20 <= share <= 80:
            yield f"walkable share {share:.1f}%"

    assert _fail_list(maps, check) == []


def test_same_seed_same_level_and_different_seeds_differ():
    first, second = GeneratedMap(1, 12345), GeneratedMap(1, 12345)
    assert first.walls == second.walls
    assert first.player == second.player
    assert first.gateway == second.gateway
    assert first.enemies == second.enemies
    assert first.specials == second.specials
    assert GeneratedMap(1, 1).walls != GeneratedMap(1, 2).walls


@pytest.mark.parametrize("seed", [0, 2**31 - 1, 999999999])
def test_extreme_seeds_generate_playable_levels(seed):
    m = GeneratedMap(1, seed)
    assert is_floor(m.walls, m.player)
    assert m.gateway in m.reachable
