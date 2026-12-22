"""
Test grid distance calculations for exploits and effects.

Ensures that diagonals are treated as distance 1 for gameplay purposes,
not ~1.414 as with Euclidean distance.
"""

import pytest

from rsp.entities.base import Position


class TestGridDistance:
    """Test Chebyshev (grid) distance calculations."""

    def test_orthogonal_distance(self):
        """Test distance to orthogonal neighbors is 1."""
        center = Position(5, 5)

        # North
        assert center.grid_distance_to(Position(5, 4)) == 1
        # South
        assert center.grid_distance_to(Position(5, 6)) == 1
        # East
        assert center.grid_distance_to(Position(6, 5)) == 1
        # West
        assert center.grid_distance_to(Position(4, 5)) == 1

    def test_diagonal_distance(self):
        """Test distance to diagonal neighbors is 1 (NOT ~1.414)."""
        center = Position(5, 5)

        # Northeast
        assert center.grid_distance_to(Position(6, 4)) == 1
        # Southeast
        assert center.grid_distance_to(Position(6, 6)) == 1
        # Southwest
        assert center.grid_distance_to(Position(4, 6)) == 1
        # Northwest
        assert center.grid_distance_to(Position(4, 4)) == 1

    def test_all_8_adjacent_tiles_are_range_1(self):
        """Test that all 8 surrounding tiles are exactly distance 1."""
        center = Position(10, 10)

        # All 8 adjacent tiles
        adjacent = [
            Position(9, 9),  # NW
            Position(10, 9),  # N
            Position(11, 9),  # NE
            Position(11, 10),  # E
            Position(11, 11),  # SE
            Position(10, 11),  # S
            Position(9, 11),  # SW
            Position(9, 10),  # W
        ]

        for adj_pos in adjacent:
            assert (
                center.grid_distance_to(adj_pos) == 1
            ), f"Position {adj_pos} should be distance 1 from {center}"

    def test_distant_positions(self):
        """Test grid distance for non-adjacent positions."""
        center = Position(0, 0)

        # Two steps orthogonal
        assert center.grid_distance_to(Position(2, 0)) == 2
        assert center.grid_distance_to(Position(0, 2)) == 2

        # Two steps diagonal
        assert center.grid_distance_to(Position(2, 2)) == 2

        # Mixed distance (takes max of x/y difference)
        assert center.grid_distance_to(Position(3, 1)) == 3
        assert center.grid_distance_to(Position(1, 3)) == 3
        assert center.grid_distance_to(Position(5, 2)) == 5

    def test_comparison_euclidean_vs_grid(self):
        """Test that Euclidean and grid distances differ for diagonals."""
        center = Position(0, 0)
        diagonal = Position(1, 1)

        # Euclidean distance to diagonal is sqrt(2) ≈ 1.414
        euclidean = center.distance_to(diagonal)
        assert 1.4 < euclidean < 1.5

        # Grid distance to diagonal is exactly 1
        grid = center.grid_distance_to(diagonal)
        assert grid == 1

        # They should be different
        assert euclidean != grid

    def test_zero_distance(self):
        """Test distance to self is 0."""
        pos = Position(5, 5)
        assert pos.grid_distance_to(pos) == 0

    def test_grid_distance_none_raises_error(self):
        """Test that distance to None raises ValueError."""
        pos = Position(5, 5)
        with pytest.raises(ValueError, match="Cannot calculate distance to None"):
            pos.grid_distance_to(None)


class TestBufferOverflowRange:
    """Test that buffer overflow can target diagonals."""

    def test_buffer_overflow_targets_all_8_adjacent(self):
        """
        Test that buffer overflow (range 1) can target all 8 adjacent tiles.

        This is a critical gameplay mechanic - range-1 exploits MUST work
        on diagonals, not just orthogonal neighbors.
        """
        from unittest.mock import Mock

        from rsp.combat.combat import ExploitSystem
        from rsp.core.data import GameData

        # Create mock game
        game = Mock()
        game.player = Mock()
        game.player.position = Position(10, 10)
        game.player.inventory_manager = Mock()
        game.player.inventory_manager.equipped_exploits = ["buffer_overflow"]
        game.player.heat = 0
        game.player.max_heat = 100
        game.player.temporary_effects = {"exploit_efficiency_turns": 0}
        game.message_log = Mock()
        game.sound_manager = Mock()
        game.enemies = []

        # Create exploit system
        exploit_system = ExploitSystem(game)
        exploit = GameData.EXPLOITS["buffer_overflow"]

        # Test all 8 adjacent positions
        adjacent_positions = [
            Position(9, 9),  # NW diagonal
            Position(10, 9),  # N orthogonal
            Position(11, 9),  # NE diagonal
            Position(11, 10),  # E orthogonal
            Position(11, 11),  # SE diagonal
            Position(10, 11),  # S orthogonal
            Position(9, 11),  # SW diagonal
            Position(9, 10),  # W orthogonal
        ]

        for pos in adjacent_positions:
            # Should pass validation (even though no enemy at target)
            result = exploit_system._validate_target(exploit, pos)
            assert result, f"Buffer overflow should be able to target {pos} (adjacent to player)"

        # Test that range 2 is out of range
        out_of_range = Position(12, 12)  # 2 diagonal steps away
        result = exploit_system._validate_target(exploit, out_of_range)
        assert not result, "Buffer overflow should NOT target positions at range 2"


class TestPositionSerialization:
    """Test Position serialization helpers for save/load."""

    def test_to_coord_string(self):
        """Position.to_coord_string() creates correct format."""
        pos = Position(10, 25)
        assert pos.to_coord_string() == "10,25"

    def test_to_coord_string_negative(self):
        """to_coord_string handles negative coordinates."""
        pos = Position(-5, -10)
        assert pos.to_coord_string() == "-5,-10"

    def test_to_coord_string_zero(self):
        """to_coord_string handles zero coordinates."""
        pos = Position(0, 0)
        assert pos.to_coord_string() == "0,0"

    def test_parse_coordinate_string(self):
        """parse_coordinate_string parses valid string."""
        from rsp.entities.position import parse_coordinate_string

        result = parse_coordinate_string("10,25")
        assert result is not None
        assert result.x == 10
        assert result.y == 25

    def test_parse_coordinate_string_invalid(self):
        """parse_coordinate_string returns None for invalid input."""
        from rsp.entities.position import parse_coordinate_string

        assert parse_coordinate_string("invalid") is None
        assert parse_coordinate_string("10") is None
        assert parse_coordinate_string("") is None
        assert parse_coordinate_string("a,b") is None

    def test_tuple_to_coord_string(self):
        """tuple_to_coord_string creates correct format."""
        from rsp.entities.position import tuple_to_coord_string

        assert tuple_to_coord_string((10, 25)) == "10,25"
        assert tuple_to_coord_string((0, 0)) == "0,0"

    def test_serialize_position_dict(self):
        """serialize_position_dict converts dict keys correctly."""
        from rsp.entities.position import serialize_position_dict

        # Test with tuple keys
        data = {(10, 25): "value1", (0, 0): "value2"}
        result = serialize_position_dict(data)
        assert result == {"10,25": "value1", "0,0": "value2"}

        # Test with Position keys
        data = {Position(5, 5): "a", Position(10, 10): "b"}
        result = serialize_position_dict(data)
        assert result == {"5,5": "a", "10,10": "b"}

    def test_deserialize_position_dict_as_tuple(self):
        """deserialize_position_dict with as_tuple=True."""
        from rsp.entities.position import deserialize_position_dict

        data = {"10,25": "value1", "0,0": "value2"}
        result = deserialize_position_dict(data, as_tuple=True)
        assert result == {(10, 25): "value1", (0, 0): "value2"}

    def test_deserialize_position_dict_as_position(self):
        """deserialize_position_dict with as_tuple=False."""
        from rsp.entities.position import deserialize_position_dict

        data = {"5,5": "value"}
        result = deserialize_position_dict(data, as_tuple=False)
        assert Position(5, 5) in result
        assert result[Position(5, 5)] == "value"

    def test_deserialize_skips_invalid_keys(self):
        """deserialize_position_dict skips invalid coordinate strings."""
        from rsp.entities.position import deserialize_position_dict

        data = {"10,25": "valid", "invalid": "skip", "a,b": "skip2"}
        result = deserialize_position_dict(data)
        assert result == {(10, 25): "valid"}

    def test_serialize_deserialize_roundtrip(self):
        """Roundtrip serialization preserves data."""
        from rsp.entities.position import deserialize_position_dict, serialize_position_dict

        original = {(5, 10): "data1", (20, 30): "data2"}
        serialized = serialize_position_dict(original)
        restored = deserialize_position_dict(serialized)
        assert restored == original
