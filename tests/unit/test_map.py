#!/usr/bin/env python3
"""
Unit tests for map data structure operations.
Tests the actual GameMap class and map query functionality.
"""

from unittest.mock import Mock, patch

from rsp.combat.inventory import CodeHack, ExploitItem
from rsp.entities.base import Position

# Import actual map classes
from rsp.level.map import GameMap, RestoreNode


class TestGameMapInitialization:
    """Test GameMap initialization and basic properties."""

    def test_game_map_initialization(self):
        """GameMap initializes with correct dimensions and empty collections."""
        game_map = GameMap(width=50, height=30)

        assert game_map.width == 50
        assert game_map.height == 30

        # Terrain sets should be empty initially
        assert len(game_map.walls) == 0
        assert len(game_map.blind_spots) == 0

        # Feature sets should be empty initially
        assert len(game_map.cooling_nodes) == 0
        assert len(game_map.cpu_recovery_nodes) == 0
        assert len(game_map.ghost_nodes) == 0

        # Item dictionaries should be empty initially
        assert len(game_map.code_hacks) == 0
        assert len(game_map.exploit_pickups) == 0
        assert len(game_map.permanent_upgrades) == 0
        assert len(game_map.story_fragments) == 0

        # Special locations should be None initially
        assert game_map.gateway is None

        # Memory systems should be empty initially
        assert len(game_map.explored_tiles) == 0
        assert len(game_map.last_known_enemy_positions) == 0


class TestTerrainQueries:
    """Test terrain checking methods."""

    def test_is_wall_basic(self):
        """is_wall correctly identifies walls."""
        game_map = GameMap(50, 30)
        test_pos = Position(10, 15)

        # Initially no walls
        assert game_map.is_wall(test_pos) is False

        # Add wall at position
        game_map.walls.add((10, 15))
        assert game_map.is_wall(test_pos) is True

        # Other positions should still be non-walls
        other_pos = Position(11, 15)
        assert game_map.is_wall(other_pos) is False

    def test_is_wall_out_of_bounds(self):
        """is_wall returns True for out-of-bounds positions."""
        game_map = GameMap(50, 30)

        out_of_bounds_positions = [
            Position(-1, 10),  # Negative X
            Position(10, -1),  # Negative Y
            Position(50, 10),  # X >= width
            Position(10, 30),  # Y >= height
            Position(100, 100),  # Both out of bounds
        ]

        for pos in out_of_bounds_positions:
            assert game_map.is_wall(pos) is True

    def test_is_blind_spot_basic(self):
        """is_blind_spot correctly identifies blind spot areas."""
        game_map = GameMap(50, 30)
        test_pos = Position(20, 10)

        # Initially no blind spots
        assert game_map.is_blind_spot(test_pos) is False

        # Add blind spot at position
        game_map.blind_spots.add((20, 10))
        assert game_map.is_blind_spot(test_pos) is True

    def test_is_blind_spot_ghost_nodes(self):
        """is_blind_spot also considers ghost nodes as blind spots."""
        game_map = GameMap(50, 30)
        test_pos = Position(25, 15)

        # Ghost nodes function as blind spots
        game_map.ghost_nodes[(25, 15)] = RestoreNode(node_type="ghost")
        assert game_map.is_blind_spot(test_pos) is True

    def test_is_blind_spot_out_of_bounds(self):
        """is_blind_spot returns False for out-of-bounds positions."""
        game_map = GameMap(50, 30)

        out_of_bounds_pos = Position(-5, -5)
        assert game_map.is_blind_spot(out_of_bounds_pos) is False

    def test_terrain_independence(self):
        """Different terrain types are independent."""
        game_map = GameMap(40, 25)
        pos = Position(15, 12)

        # Position can have multiple terrain features simultaneously
        game_map.walls.add((15, 12))
        game_map.blind_spots.add((15, 12))

        assert game_map.is_wall(pos) is True
        assert game_map.is_blind_spot(pos) is True


class TestFeatureNodes:
    """Test special feature node checking methods."""

    def test_cooling_node_trace_level(self):
        """is_cooling_node correctly identifies cooling nodes."""
        game_map = GameMap(50, 30)
        node_pos = Position(30, 20)

        assert game_map.is_cooling_node(node_pos) is False

        game_map.cooling_nodes[(30, 20)] = RestoreNode(node_type="cooling")
        assert game_map.is_cooling_node(node_pos) is True

    def test_cpu_recovery_node_trace_level(self):
        """is_cpu_recovery_node correctly identifies CPU recovery nodes."""
        game_map = GameMap(50, 30)
        node_pos = Position(35, 25)

        assert game_map.is_cpu_recovery_node(node_pos) is False

        game_map.cpu_recovery_nodes[(35, 25)] = RestoreNode(node_type="cpu")
        assert game_map.is_cpu_recovery_node(node_pos) is True

    def test_ghost_node_trace_level(self):
        """is_ghost_node correctly identifies ghost nodes."""
        game_map = GameMap(50, 30)
        node_pos = Position(40, 18)

        assert game_map.is_ghost_node(node_pos) is False

        game_map.ghost_nodes[(40, 18)] = RestoreNode(node_type="ghost")
        assert game_map.is_ghost_node(node_pos) is True

    def test_multiple_node_types(self):
        """Multiple node types can coexist at the same position."""
        game_map = GameMap(50, 30)
        pos = Position(25, 15)

        # Add multiple node types at same position (though unusual)
        game_map.cooling_nodes[(25, 15)] = RestoreNode(node_type="cooling")
        game_map.cpu_recovery_nodes[(25, 15)] = RestoreNode(node_type="cpu")
        game_map.ghost_nodes[(25, 15)] = RestoreNode(node_type="ghost")

        assert game_map.is_cooling_node(pos) is True
        assert game_map.is_cpu_recovery_node(pos) is True
        assert game_map.is_ghost_node(pos) is True
        # Ghost nodes also function as shadows
        assert game_map.is_blind_spot(pos) is True


class TestItemRetrieval:
    """Test item retrieval methods."""

    def test_get_code_hack(self):
        """get_code_hack retrieves code hacks correctly."""
        game_map = GameMap(50, 30)
        pos = Position(12, 8)

        # No code hack initially
        assert game_map.get_code_hack(pos) is None

        # Add code hack
        mock_code_hack = Mock(spec=CodeHack)
        game_map.code_hacks[(12, 8)] = mock_code_hack

        retrieved_hack = game_map.get_code_hack(pos)
        assert retrieved_hack is mock_code_hack

    def test_get_exploit_pickup(self):
        """get_exploit_pickup retrieves exploit items correctly."""
        game_map = GameMap(50, 30)
        pos = Position(18, 22)

        # No exploit pickup initially
        assert game_map.get_exploit_pickup(pos) is None

        # Add exploit pickup
        mock_exploit = Mock(spec=ExploitItem)
        game_map.exploit_pickups[(18, 22)] = mock_exploit

        retrieved_exploit = game_map.get_exploit_pickup(pos)
        assert retrieved_exploit is mock_exploit

    def test_multiple_items_at_different_positions(self):
        """Different items can be placed at different positions."""
        game_map = GameMap(50, 30)

        pos1 = Position(10, 10)
        pos2 = Position(20, 20)

        mock_code_hack = Mock(spec=CodeHack)
        mock_exploit = Mock(spec=ExploitItem)

        game_map.code_hacks[(10, 10)] = mock_code_hack
        game_map.exploit_pickups[(20, 20)] = mock_exploit

        # Items should be retrievable at their respective positions
        assert game_map.get_code_hack(pos1) is mock_code_hack
        assert game_map.get_exploit_pickup(pos2) is mock_exploit

        # And not at other positions
        assert game_map.get_code_hack(pos2) is None
        assert game_map.get_exploit_pickup(pos1) is None


class TestPositionValidation:
    """Test position validation methods."""

    def test_is_valid_position_basic(self):
        """is_valid_position correctly validates positions."""
        game_map = GameMap(40, 25)

        # Valid positions within bounds
        valid_positions = [
            Position(0, 0),  # Corner
            Position(20, 12),  # Center
            Position(39, 24),  # Opposite corner
        ]

        for pos in valid_positions:
            assert game_map.is_valid_position(pos) is True

    def test_is_valid_position_out_of_bounds(self):
        """is_valid_position rejects out-of-bounds positions."""
        game_map = GameMap(40, 25)

        invalid_positions = [
            Position(-1, 10),  # Negative X
            Position(10, -1),  # Negative Y
            Position(40, 10),  # X >= width
            Position(10, 25),  # Y >= height
        ]

        for pos in invalid_positions:
            assert game_map.is_valid_position(pos) is False

    def test_is_valid_position_walls_block(self):
        """is_valid_position rejects positions with walls."""
        game_map = GameMap(40, 25)
        wall_pos = Position(15, 10)

        # Initially valid (no wall)
        assert game_map.is_valid_position(wall_pos) is True

        # Add wall - should become invalid
        game_map.walls.add((15, 10))
        assert game_map.is_valid_position(wall_pos) is False

    def test_is_valid_position_shadows_allow_movement(self):
        """is_valid_position allows movement through shadows."""
        game_map = GameMap(40, 25)
        shadow_pos = Position(20, 15)

        # Add shadow - should still be valid for movement
        game_map.blind_spots.add((20, 15))
        assert game_map.is_valid_position(shadow_pos) is True


class TestLineOfSight:
    """Test line of sight calculation methods."""

    def test_has_line_of_sight_clear_path(self):
        """has_line_of_sight returns True for clear paths."""
        game_map = GameMap(50, 30)
        start = Position(10, 10)
        end = Position(15, 10)  # Same row, clear line

        # No walls between positions
        assert game_map.has_line_of_sight(start, end)

    def test_can_see_position_with_range(self):
        """can_see_position considers vision range."""
        game_map = GameMap(50, 30)
        start = Position(10, 10)
        end = Position(20, 10)  # 10 tiles away

        vision_range = 5  # Too short to see end position

        result = game_map.can_see_position(start, end, vision_range)
        assert result is False

        vision_range = 15  # Long enough to see end position
        with patch.object(game_map, "has_line_of_sight", return_value=True):
            result = game_map.can_see_position(start, end, vision_range)
            assert result

    def test_bresenham_los_clear_path(self):
        """has_line_of_sight_bresenham returns True for clear paths."""
        game_map = GameMap(50, 30)
        start = Position(10, 10)
        end = Position(15, 10)  # Same row, clear line

        assert game_map.has_line_of_sight_bresenham(start, end) is True

    def test_bresenham_los_blocked_by_wall(self):
        """has_line_of_sight_bresenham returns False when wall blocks."""
        game_map = GameMap(50, 30)
        start = Position(10, 10)
        end = Position(15, 10)

        # Add wall between positions
        game_map.walls.add((12, 10))

        assert game_map.has_line_of_sight_bresenham(start, end) is False

    def test_bresenham_los_diagonal(self):
        """has_line_of_sight_bresenham works for diagonal lines."""
        game_map = GameMap(50, 30)
        start = Position(5, 5)
        end = Position(10, 10)  # Diagonal path

        assert game_map.has_line_of_sight_bresenham(start, end) is True

        # Add wall on diagonal
        game_map.walls.add((7, 7))
        assert game_map.has_line_of_sight_bresenham(start, end) is False

    def test_bresenham_los_same_position(self):
        """has_line_of_sight_bresenham returns True for same position."""
        game_map = GameMap(50, 30)
        pos = Position(10, 10)

        assert game_map.has_line_of_sight_bresenham(pos, pos) is True

    def test_bresenham_los_invalid_positions(self):
        """has_line_of_sight_bresenham returns False for invalid positions."""
        game_map = GameMap(50, 30)
        valid = Position(10, 10)
        invalid = Position(-1, 10)

        assert game_map.has_line_of_sight_bresenham(valid, invalid) is False
        assert game_map.has_line_of_sight_bresenham(invalid, valid) is False


class TestTransparencyCache:
    """Test transparency caching system."""

    def test_transparency_map_marks_walls_opaque_in_y_x_order(self):
        """Walls are False at [y, x]; the transposed cell stays transparent."""
        game_map = GameMap(30, 20)
        game_map.walls.add((12, 5))

        transparency = game_map._get_transparency_map()

        assert transparency.shape == (20, 30)
        assert not transparency[5, 12]
        assert transparency[12, 5]
        assert transparency.sum() == 30 * 20 - 1

    def test_new_wall_seen_only_after_invalidation(self):
        game_map = GameMap(30, 20)
        assert game_map._get_transparency_map()[8, 12]

        game_map.walls.add((12, 8))
        assert game_map._get_transparency_map()[8, 12], "cached until invalidated"

        game_map.invalidate_transparency_cache()
        assert not game_map._get_transparency_map()[8, 12]

    def test_invalidate_transparency_cache(self):
        """invalidate_transparency_cache clears the cache."""
        game_map = GameMap(30, 20)

        # Add walls and create transparency cache
        game_map.walls.add((5, 5))
        transparency_map = game_map._get_transparency_map()

        # Cache should exist after first call
        assert hasattr(game_map, "_transparency_cache")

        # Invalidating should clear the cache
        game_map.invalidate_transparency_cache()

        # Cache should be deleted entirely (not just set to None)
        assert not hasattr(game_map, "_transparency_cache")


class TestMapIntegration:
    """Test integration between different map systems."""

    def test_complex_map_state(self):
        """GameMap can handle complex states with multiple features."""
        game_map = GameMap(60, 40)

        # Add various terrain features
        game_map.walls.update([(10, 10), (11, 10), (12, 10)])  # Wall line
        game_map.blind_spots.update([(5, 5), (6, 6), (7, 7)])  # Shadow area

        # Add special nodes
        game_map.cooling_nodes[(20, 20)] = RestoreNode(node_type="cooling")
        game_map.cpu_recovery_nodes[(25, 25)] = RestoreNode(node_type="cpu")
        game_map.ghost_nodes[(30, 30)] = RestoreNode(node_type="ghost")

        # Add items
        mock_code_hack = Mock(spec=CodeHack)
        mock_exploit = Mock(spec=ExploitItem)
        game_map.code_hacks[(15, 15)] = mock_code_hack
        game_map.exploit_pickups[(35, 35)] = mock_exploit

        # Set gateway
        game_map.gateway = Position(55, 35)

        # Add explored tiles
        game_map.explored_tiles.update([(i, j) for i in range(10, 15) for j in range(10, 15)])

        # Verify all systems work together
        assert game_map.is_wall(Position(10, 10)) is True
        assert game_map.is_blind_spot(Position(5, 5)) is True
        assert game_map.is_cooling_node(Position(20, 20)) is True
        assert game_map.get_code_hack(Position(15, 15)) is mock_code_hack
        assert game_map.gateway.x == 55
        assert len(game_map.explored_tiles) == 25

    def test_map_state_consistency(self):
        """Map state remains consistent across operations."""
        game_map = GameMap(50, 30)

        # Add overlapping features at same position
        pos = Position(25, 15)
        game_map.walls.add((25, 15))
        game_map.blind_spots.add((25, 15))
        game_map.cooling_nodes[(25, 15)] = RestoreNode(node_type="cooling")

        # Wall should block movement
        assert game_map.is_valid_position(pos) is False
        # But other features should still be detectable
        assert game_map.is_blind_spot(pos) is True
        assert game_map.is_cooling_node(pos) is True

    def test_map_boundary_handling(self):
        """Map handles boundary conditions gracefully."""
        game_map = GameMap(10, 10)  # Small map for testing boundaries

        boundary_positions = [
            Position(0, 0),  # Top-left corner
            Position(9, 0),  # Top-right corner
            Position(0, 9),  # Bottom-left corner
            Position(9, 9),  # Bottom-right corner
            Position(5, 0),  # Top edge
            Position(5, 9),  # Bottom edge
            Position(0, 5),  # Left edge
            Position(9, 5),  # Right edge
        ]

        for pos in boundary_positions:
            # All boundary positions should be valid for queries
            assert game_map.is_wall(pos) is False  # No walls initially
            assert game_map.is_blind_spot(pos) is False  # No shadows initially
            assert game_map.is_valid_position(pos) is True  # Valid for movement

            # Should be able to add features at boundary positions
            game_map.walls.add((pos.x, pos.y))
            assert game_map.is_wall(pos) is True
