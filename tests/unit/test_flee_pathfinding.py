"""
Dijkstra maps and flee moves (PathfindingHelper) on a real GameMap.

Fleeing enemies step to the neighbour that is furthest from every threat.
Maps use [y, x] indexing like every tcod array.
"""

from types import SimpleNamespace

import numpy as np

from rsp.entities.base import Position, PositionValidator
from rsp.level.map import GameMap
from rsp.level.pathfinding import PathfindingHelper


def _engine(*enemies):
    return SimpleNamespace(enemies=list(enemies))


def _enemy(enemy_id, x, y):
    return SimpleNamespace(id=enemy_id, x=x, y=y, position=Position(x, y))


def _corridor_map():
    """A 20x7 map: walls everywhere except the row y=3."""
    game_map = GameMap(20, 7)
    for x in range(20):
        for y in range(7):
            if y != 3:
                game_map.walls.add((x, y))
    return game_map


class TestDijkstraMap:
    def test_distance_grows_away_from_the_goal(self):
        game_map = _corridor_map()
        mover = _enemy(1, 10, 3)
        dmap = PathfindingHelper.create_dijkstra_map(
            [Position(2, 3)], game_map, _engine(mover), mover
        )

        assert dmap.shape == (7, 20)
        assert dmap[3, 2] == 0
        assert dmap[3, 3] < dmap[3, 6] < dmap[3, 12]

    def test_other_enemies_block_the_path(self):
        game_map = _corridor_map()
        mover = _enemy(1, 15, 3)
        blocker = _enemy(2, 8, 3)
        dmap = PathfindingHelper.create_dijkstra_map(
            [Position(2, 3)], game_map, _engine(mover, blocker), mover
        )

        unreachable = dmap[3, 15]
        assert unreachable > dmap[3, 5] * 10  # cut off behind the blocker

    def test_the_moving_enemy_does_not_block_itself(self):
        game_map = _corridor_map()
        mover = _enemy(1, 8, 3)
        dmap = PathfindingHelper.create_dijkstra_map(
            [Position(2, 3)], game_map, _engine(mover), mover
        )
        assert dmap[3, 12] < dmap[3, 15]


class TestFleeMove:
    def test_flees_away_from_the_threat(self):
        game_map = _corridor_map()
        mover = _enemy(1, 10, 3)
        dmap = PathfindingHelper.create_dijkstra_map(
            [Position(2, 3)], game_map, _engine(mover), mover
        )

        assert PathfindingHelper.get_flee_move(Position(10, 3), dmap, game_map) == (1, 0)

    def test_flees_diagonally_in_the_open(self):
        game_map = GameMap(20, 20)
        mover = _enemy(1, 10, 10)
        dmap = PathfindingHelper.create_dijkstra_map(
            [Position(5, 5)], game_map, _engine(mover), mover
        )

        assert PathfindingHelper.get_flee_move(Position(10, 10), dmap, game_map) == (1, 1)

    def test_cornered_enemy_has_no_flee_move(self):
        game_map = _corridor_map()
        mover = _enemy(1, 19, 3)
        dmap = PathfindingHelper.create_dijkstra_map(
            [Position(2, 3)], game_map, _engine(mover), mover
        )

        assert PathfindingHelper.get_flee_move(Position(19, 3), dmap, game_map) is None

    def test_out_of_bounds_or_empty_map_gives_none(self):
        game_map = _corridor_map()
        assert PathfindingHelper.get_flee_move(Position(1, 3), None, game_map) is None
        assert PathfindingHelper.get_flee_move(Position(1, 3), np.zeros((0, 0)), game_map) is None
        small = np.zeros((2, 2))
        assert PathfindingHelper.get_flee_move(Position(10, 3), small, game_map) is None


class TestEnemyMovementValidation:
    def test_enemy_cannot_step_onto_player_wall_or_other_enemy(self):
        game_map = _corridor_map()
        me = _enemy(1, 5, 3)
        other = _enemy(2, 7, 3)
        player_pos = Position(3, 3)
        valid = PositionValidator.is_valid_for_enemy_movement

        assert valid(Position(6, 3), game_map, [me, other], player_pos, me)
        assert not valid(player_pos, game_map, [me, other], player_pos, me)
        assert not valid(Position(7, 3), game_map, [me, other], player_pos, me)
        assert not valid(Position(6, 2), game_map, [me, other], player_pos, me)
        # Its own tile is not "occupied by another enemy"
        assert valid(Position(5, 3), game_map, [me, other], player_pos, me)
