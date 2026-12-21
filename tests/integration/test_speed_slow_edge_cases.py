#!/usr/bin/env python3
"""
Integration tests for speed/slow system edge cases.

These tests cover critical interactions between speed boost, inhibitor slow,
and turn processing that were identified as gaps in test coverage.
"""

import pytest


class TestSpeedBoostExpiration:
    """Test that speed boost expiration properly resets speed_moves_remaining."""

    def test_speed_boost_expiration_clears_remaining_moves(self, basic_game_engine):
        """
        When speed_boost_turns expires, speed_moves_remaining should be reset to 0.

        Regression test for bug where player would get 1 extra move after
        speed boost expired because speed_moves_remaining wasn't cleared.
        """
        player = basic_game_engine.player

        # Set up: player has speed boost with remaining moves
        player.temporary_effects["speed_boost_turns"] = 1  # Last turn of boost
        player.speed_moves_remaining = 2  # Still has moves from this boost turn

        # Simulate effect expiration by calling the effect processing
        basic_game_engine.turn_processor._process_temporary_effects(player)

        # After speed boost expires, speed_moves_remaining should be 0
        assert player.speed_moves_remaining == 0
        assert player.temporary_effects["speed_boost_turns"] == 0

    def test_speed_boost_not_expired_keeps_remaining_moves(self, basic_game_engine):
        """Speed moves should NOT be cleared if boost hasn't expired yet."""
        player = basic_game_engine.player

        # Set up: player has multiple turns of boost remaining
        player.temporary_effects["speed_boost_turns"] = 3
        player.speed_moves_remaining = 1

        # Process effects - boost shouldn't expire
        basic_game_engine.turn_processor._process_temporary_effects(player)

        # speed_moves_remaining should be preserved (boost still active)
        assert player.speed_moves_remaining == 1
        assert player.temporary_effects["speed_boost_turns"] == 2


class TestBlindedSeekEnemyMovement:
    """Test that blinded SEEK enemies use random movement instead of standing still."""

    @pytest.mark.parametrize("blinded,expect_moves", [(3, True), (0, False)])
    def test_blinded_seek_enemy_moves_randomly(self, monkeypatch, blinded, expect_moves):
        """
        SEEK enemies that get blinded should use random movement.

        Previously blinded SEEK enemies would stand still because
        _get_current_target returned None and they weren't RANDOM type.
        Control: an unblinded SEEK enemy with no target keeps an empty queue.
        """
        from unittest.mock import Mock

        from rsp.entities.base import EnemyMovement, EnemyState, Position
        from tests.fixtures.simple_fixtures import enemy_builder, map_builder

        game_map = map_builder(width=30, height=30)
        enemy = enemy_builder("bot", pos=(15, 15))
        monkeypatch.setattr(enemy, "get_movement_type", lambda: EnemyMovement.SEEK)
        if blinded:
            enemy.apply_blind(blinded)
        assert enemy.state == EnemyState.UNAWARE
        player = Mock()
        player.position = Position(2, 2)
        player.x, player.y = 2, 2
        player.is_invisible = Mock(return_value=False)
        engine = Mock()
        engine.enemies = [enemy]

        enemy._ensure_queue_full(game_map, player, engine)

        assert (len(enemy.move_queue) > 0) is expect_moves


class TestSpecialNodeHelper:
    """Test the new get_special_node_type helper method."""

    def test_get_special_node_type_cooling(self, basic_game_engine):
        """get_special_node_type returns 'cooling' for cooling nodes."""
        from rsp.entities.base import Position
        from rsp.level.map import RestoreNode

        game_map = basic_game_engine.game_map
        pos = Position(5, 5)

        # Add a cooling node
        game_map.cooling_nodes[(5, 5)] = RestoreNode(node_type="cooling")

        assert game_map.get_special_node_type(pos) == "cooling"

    def test_get_special_node_type_cpu(self, basic_game_engine):
        """get_special_node_type returns 'cpu' for CPU recovery nodes."""
        from rsp.entities.base import Position
        from rsp.level.map import RestoreNode

        game_map = basic_game_engine.game_map
        pos = Position(6, 6)

        game_map.cpu_recovery_nodes[(6, 6)] = RestoreNode(node_type="cpu")

        assert game_map.get_special_node_type(pos) == "cpu"

    def test_get_special_node_type_ghost(self, basic_game_engine):
        """get_special_node_type returns 'ghost' for ghost nodes."""
        from rsp.entities.base import Position
        from rsp.level.map import RestoreNode

        game_map = basic_game_engine.game_map
        pos = Position(7, 7)

        game_map.ghost_nodes[(7, 7)] = RestoreNode(node_type="ghost")

        assert game_map.get_special_node_type(pos) == "ghost"

    def test_get_special_node_type_none(self, basic_game_engine):
        """get_special_node_type returns None for non-special tiles."""
        from rsp.entities.base import Position

        game_map = basic_game_engine.game_map
        pos = Position(8, 8)

        assert game_map.get_special_node_type(pos) is None

    def test_is_special_node_true(self, basic_game_engine):
        """is_special_node returns True for any special node."""
        from rsp.entities.base import Position
        from rsp.level.map import RestoreNode

        game_map = basic_game_engine.game_map

        game_map.cooling_nodes[(9, 9)] = RestoreNode(node_type="cooling")

        assert game_map.is_special_node(Position(9, 9)) is True

    def test_is_special_node_false(self, basic_game_engine):
        """is_special_node returns False for regular tiles."""
        from rsp.entities.base import Position

        game_map = basic_game_engine.game_map

        assert game_map.is_special_node(Position(10, 10)) is False
