#!/usr/bin/env python3
"""
Map Generation Tests - Focus on Real Behavior
Tests for map generation using real objects and integration testing.
Removed over-mocked unit tests that test implementation details.
"""

from unittest.mock import Mock

import pytest

from rsp.core.config import GameConfig, RoomGenerationConfig
from rsp.entities.base import Position
from rsp.level.generator import LevelGenerator
from rsp.level.map import GameMap, RestoreNode


class TestMapGeneration:
    """Test suite for map generation and level functionality."""

    def setup_method(self):
        """Setup common test objects."""
        self.game_map = GameMap(GameConfig.MAP_WIDTH, GameConfig.MAP_HEIGHT)
        self.level_generator = LevelGenerator(self.game_map)

        # Store original config values for restoration
        self.original_config = {
            "MIN_ROOMS_BASE": RoomGenerationConfig.MIN_ROOMS_BASE,
            "MAX_ROOMS": RoomGenerationConfig.MAX_ROOMS,
            "MIN_ROOM_SIZE": RoomGenerationConfig.MIN_ROOM_SIZE,
            "MAX_ROOM_SIZE": RoomGenerationConfig.MAX_ROOM_SIZE,
            "ROOM_PADDING": RoomGenerationConfig.ROOM_PADDING,
        }

    def teardown_method(self):
        """Restore original configuration values."""
        for key, value in self.original_config.items():
            setattr(RoomGenerationConfig, key, value)


class TestRoomGeneration(TestMapGeneration):
    """Test room generation with real LevelGenerator."""

    def test_room_carving(self):
        """Room carving removes walls correctly."""
        # Fill map with walls first
        for x in range(self.game_map.width):
            for y in range(self.game_map.height):
                self.game_map.walls.add((x, y))

        # Carve a room
        test_room = (5, 5, 10, 8)  # x, y, width, height
        self.level_generator.room_generator.carve_room(test_room)

        # Check that walls were removed in the room area
        for x in range(5, 15):
            for y in range(5, 13):
                assert (x, y) not in self.game_map.walls

        # Check that walls outside the room remain
        assert (4, 5) in self.game_map.walls
        assert (15, 5) in self.game_map.walls
        assert (5, 4) in self.game_map.walls
        assert (5, 13) in self.game_map.walls

    def test_room_overlap_detection(self):
        """Room overlap detection works correctly."""
        existing_rooms = [(5, 5, 10, 8), (20, 20, 6, 6)]

        # Test non-overlapping room
        non_overlapping = (30, 30, 5, 5)
        assert not self.level_generator.room_generator.room_overlaps(
            non_overlapping, existing_rooms
        )

        # Test overlapping room (direct overlap)
        overlapping_direct = (7, 7, 5, 5)
        assert self.level_generator.room_generator.room_overlaps(overlapping_direct, existing_rooms)

        # Test overlapping room considering padding
        padding = RoomGenerationConfig.ROOM_PADDING
        overlapping_padding = (15 - padding, 5, 5, 5)
        assert self.level_generator.room_generator.room_overlaps(
            overlapping_padding, existing_rooms
        )

        # Test edge case - just outside padding
        just_outside = (15 + padding + 1, 5, 5, 5)
        assert not self.level_generator.room_generator.room_overlaps(just_outside, existing_rooms)

    def test_spawn_room_generation(self):
        """Spawn room is generated at fixed location."""
        rooms = self.level_generator.room_generator.create_varied_rooms(1)
        spawn_room = rooms[0]
        x, y, width, height = spawn_room

        # Spawn room should be at fixed location
        assert x == 2
        assert y == 2
        assert width == 8
        assert height == 8


class TestRoomOverlapPrevention(TestMapGeneration):
    """Test room overlap prevention with real logic."""

    def test_overlap_with_multiple_rooms(self):
        """Overlap detection works with multiple existing rooms."""
        existing_rooms = [(5, 5, 8, 6), (20, 20, 6, 8), (35, 35, 5, 5)]

        # Test room that overlaps with first room
        overlapping_1 = (7, 7, 5, 5)
        assert self.level_generator.room_generator.room_overlaps(overlapping_1, existing_rooms)

        # Test room that overlaps with second room
        overlapping_2 = (22, 22, 4, 4)
        assert self.level_generator.room_generator.room_overlaps(overlapping_2, existing_rooms)

        # Test room that doesn't overlap with any
        non_overlapping = (50, 50, 5, 5)
        assert not self.level_generator.room_generator.room_overlaps(
            non_overlapping, existing_rooms
        )

    def test_padding_consideration(self):
        """Room overlap considers padding correctly."""
        existing_rooms = [(10, 10, 10, 10)]
        padding = RoomGenerationConfig.ROOM_PADDING

        # Room exactly at padding distance should not overlap
        room_at_padding = (20 + padding, 10, 5, 5)
        assert not self.level_generator.room_generator.room_overlaps(
            room_at_padding, existing_rooms
        )

        # Room inside padding distance should overlap
        room_inside_padding = (20 + padding - 1, 10, 5, 5)
        assert self.level_generator.room_generator.room_overlaps(
            room_inside_padding, existing_rooms
        )


class TestMapConnectivity(TestMapGeneration):
    """Test map connectivity with real objects."""

    def test_room_connection_creates_corridors(self):
        """Room connection creates corridors between rooms."""
        # Create test rooms
        room1 = (5, 5, 6, 6)
        room2 = (15, 15, 6, 6)

        # Carve the rooms first
        self.level_generator.room_generator.carve_room(room1)
        self.level_generator.room_generator.carve_room(room2)

        # Create corridor between rooms
        self.level_generator.corridor_generator.create_corridor_between_rooms(room1, room2)

        # Verify corridor was created (some non-wall positions between rooms)
        room1_center = (8, 8)
        room2_center = (18, 18)

        # There should be some non-wall positions between the rooms
        path_positions = []
        for x in range(8, 19):
            if (x, 8) not in self.game_map.walls:
                path_positions.append((x, 8))
        for y in range(8, 19):
            if (18, y) not in self.game_map.walls:
                path_positions.append((18, y))

        # Should have created some corridor positions
        assert len(path_positions) > 0


class TestLevelDataManagement(TestMapGeneration):
    """Test level data clearing and management."""

    def test_level_data_clearing(self):
        """Level data clearing removes all existing data."""
        # Add some test data
        self.game_map.walls.add((5, 5))
        self.game_map.blind_spots.add((6, 6))
        self.game_map.cooling_nodes[(7, 7)] = RestoreNode(node_type="cooling")
        self.game_map.cpu_recovery_nodes[(8, 8)] = RestoreNode(node_type="cpu")
        self.game_map.ghost_nodes[(9, 9)] = RestoreNode(node_type="ghost")
        self.game_map.code_hacks[(10, 10)] = Mock()
        self.game_map.exploit_pickups[(11, 11)] = Mock()
        self.game_map.permanent_upgrades[(12, 12)] = "test_upgrade"
        self.game_map.story_fragments[(13, 13)] = Mock()
        self.game_map.explored_tiles.add((14, 14))
        self.game_map.last_known_enemy_positions[1] = (Position(15, 15), 10)

        # Clear level data
        self.level_generator._clear_level_data()

        # Verify everything is cleared
        assert len(self.game_map.walls) == 0
        assert len(self.game_map.blind_spots) == 0
        assert len(self.game_map.cooling_nodes) == 0
        assert len(self.game_map.cpu_recovery_nodes) == 0
        assert len(self.game_map.ghost_nodes) == 0
        assert len(self.game_map.code_hacks) == 0
        assert len(self.game_map.exploit_pickups) == 0
        assert len(self.game_map.permanent_upgrades) == 0
        assert len(self.game_map.story_fragments) == 0
        assert len(self.game_map.explored_tiles) == 0
        assert len(self.game_map.last_known_enemy_positions) == 0


class TestMapBoundaryConditions(TestMapGeneration):
    """Test map boundary conditions and edge cases."""

    def test_edge_case_room_placement(self):
        """Room placement near boundaries works correctly."""
        # Test room placement near boundaries
        edge_room = (GameConfig.MAP_WIDTH - 10, GameConfig.MAP_HEIGHT - 10, 5, 5)

        # This should not crash
        self.level_generator.room_generator.carve_room(edge_room)

        # Room should be carved properly within bounds
        for x in range(GameConfig.MAP_WIDTH - 10, GameConfig.MAP_WIDTH - 5):
            for y in range(GameConfig.MAP_HEIGHT - 10, GameConfig.MAP_HEIGHT - 5):
                if x < GameConfig.MAP_WIDTH and y < GameConfig.MAP_HEIGHT:
                    assert (x, y) not in self.game_map.walls

    def test_minimum_room_requirements(self):
        """Level generation handles minimum room requirements."""
        # Test with very restrictive room generation
        original_max_rooms = RoomGenerationConfig.MAX_ROOMS
        RoomGenerationConfig.MAX_ROOMS = 1

        try:
            # Should still generate at least the spawn room
            rooms = self.level_generator.room_generator.create_varied_rooms(level=1)
            assert len(rooms) >= 1

            # First room should be spawn room
            spawn_room = rooms[0]
            assert spawn_room == (2, 2, 8, 8)
        finally:
            RoomGenerationConfig.MAX_ROOMS = original_max_rooms


class TestMapIntegration(TestMapGeneration):
    """Integration tests for complete map generation."""

    def test_full_level_generation_produces_valid_map(self):
        """Full level generation produces a playable map."""
        # Generate a complete level
        self.level_generator.generate_level(level=1, seed=42)

        # Basic validation - map should have walls and open areas
        assert len(self.game_map.walls) > 0

        # Should have some open areas (not everything is walls)
        open_positions = 0
        for x in range(GameConfig.MAP_WIDTH):
            for y in range(GameConfig.MAP_HEIGHT):
                if (x, y) not in self.game_map.walls:
                    open_positions += 1
        assert open_positions > 0

        # Border should be mostly walls for containment
        border_walls = 0
        for x in range(GameConfig.MAP_WIDTH):
            if (x, 0) in self.game_map.walls:
                border_walls += 1
            if (x, GameConfig.MAP_HEIGHT - 1) in self.game_map.walls:
                border_walls += 1
        for y in range(GameConfig.MAP_HEIGHT):
            if (0, y) in self.game_map.walls:
                border_walls += 1
            if (GameConfig.MAP_WIDTH - 1, y) in self.game_map.walls:
                border_walls += 1

        # Every border tile is a wall (ensure_border_walls_new); corners count twice
        assert border_walls == 2 * (GameConfig.MAP_WIDTH + GameConfig.MAP_HEIGHT)

    def test_bsp_level_generation_produces_valid_map(self):
        """BSP-based level generation creates playable map with rooms and corridors."""
        # Create level generator with BSP enabled
        game_map = GameMap(GameConfig.MAP_WIDTH, GameConfig.MAP_HEIGHT)
        bsp_generator = LevelGenerator(game_map, use_bsp=True)

        # Generate a real level using BSP
        bsp_generator.generate_level(level=1, seed=12345)

        # Map should have walls (border + interior)
        assert len(game_map.walls) > 0

        # Map should have walkable floor tiles (not all walls)
        total_tiles = GameConfig.MAP_WIDTH * GameConfig.MAP_HEIGHT
        assert len(game_map.walls) < total_tiles

        # Should have at least some rooms
        assert len(bsp_generator.last_generated_rooms) > 0

        # Should have corridor tiles
        assert len(bsp_generator.corridor_tiles) > 0

        # Verify BSP room generator was used
        from rsp.level.structure import BSPRoomGenerator

        assert isinstance(bsp_generator.room_generator, BSPRoomGenerator)


def _reachable_8way(walls, start, width, height):
    """Independent flood fill (8-way, like player movement)."""
    seen, stack = {start}, [start]
    while stack:
        x, y = stack.pop()
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                nxt = (x + dx, y + dy)
                if (
                    nxt not in seen
                    and 0 <= nxt[0] < width
                    and 0 <= nxt[1] < height
                    and nxt not in walls
                ):
                    seen.add(nxt)
                    stack.append(nxt)
    return seen


class TestUnreachableAreas(TestMapGeneration):
    """Floor the player cannot reach, and gateways cut off from spawn."""

    def _walled_map_with_rooms(self):
        """Spawn room at (2,2)-(9,9) and a sealed room at (30,12)-(35,17)."""
        for x in range(self.game_map.width):
            for y in range(self.game_map.height):
                self.game_map.walls.add((x, y))
        self.level_generator.room_generator.carve_room((2, 2, 8, 8))
        self.level_generator.room_generator.carve_room((30, 12, 6, 6))

    def test_seal_unreachable_pockets_fills_only_cut_off_floor(self):
        self._walled_map_with_rooms()
        self.game_map.blind_spots.add((31, 13))
        self.game_map.loot_room_positions = {(32, 14)}

        sealed = self.level_generator._seal_unreachable_pockets(Position(6, 6))

        assert sealed == 36
        assert all((x, y) in self.game_map.walls for x in range(30, 36) for y in range(12, 18))
        assert (31, 13) not in self.game_map.blind_spots
        assert (32, 14) not in self.game_map.loot_room_positions
        # The spawn room is untouched
        assert all((x, y) not in self.game_map.walls for x in range(2, 10) for y in range(2, 10))

    def test_seal_keeps_areas_joined_only_by_a_diagonal(self):
        """Players move diagonally, so a corner-to-corner gap is not a pocket."""
        self._walled_map_with_rooms()
        self.game_map.walls.discard((10, 10))  # touches the spawn room corner (9, 9)

        assert self.level_generator._seal_unreachable_pockets(Position(6, 6)) == 36
        assert (10, 10) not in self.game_map.walls

    def test_fix_unreachable_gateway_carves_a_path(self):
        self._walled_map_with_rooms()
        gateway = Position(32, 14)
        self.game_map.gateway = gateway
        spawn = Position(6, 6)
        width, height = self.game_map.width, self.game_map.height
        assert (32, 14) not in _reachable_8way(self.game_map.walls, (6, 6), width, height)

        self.level_generator._fix_unreachable_gateway(1, 0, spawn, gateway)

        assert (32, 14) in _reachable_8way(self.game_map.walls, (6, 6), width, height)
        carved = self.level_generator.corridor_tiles
        assert carved and all(pos not in self.game_map.walls for pos in carved)

    def test_fix_unreachable_gateway_is_deterministic(self):
        results = []
        for _ in range(2):
            self.game_map = GameMap(GameConfig.MAP_WIDTH, GameConfig.MAP_HEIGHT)
            self.level_generator = LevelGenerator(self.game_map)
            self._walled_map_with_rooms()
            self.game_map.gateway = Position(32, 14)
            self.level_generator._fix_unreachable_gateway(1, 0, Position(6, 6), Position(32, 14))
            results.append(set(self.game_map.walls))
        assert results[0] == results[1]

    def test_generated_levels_have_no_unreachable_floor(self):
        """Every floor tile of a generated level is reachable from spawn."""
        width, height = self.game_map.width, self.game_map.height
        # Without sealing, seed 34 left a 50 tile pocket and seed 26 a single tile
        for seed in (26, 34):
            self.level_generator._clear_level_data()
            self.level_generator.generate_level(level=1, seed=seed)
            floor = {
                (x, y)
                for x in range(width)
                for y in range(height)
                if (x, y) not in self.game_map.walls
            }
            assert floor == _reachable_8way(self.game_map.walls, (6, 6), width, height)


if __name__ == "__main__":
    pytest.main([__file__])
