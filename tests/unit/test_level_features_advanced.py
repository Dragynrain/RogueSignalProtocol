#!/usr/bin/env python3
"""
Unit tests for advanced Level Generation features.
Tests Phase 4-5 features: T-junctions, landmark rooms, objective-oriented placement, curved corridors, defensive positions, choke points, and zones.
"""


import random
from unittest.mock import patch

import pytest

from rsp.core.config import GameConfig
from rsp.level.generator import LevelGenerator
from rsp.level.map import GameMap


class TestPhase4AdvancedFeatures:
    """Test Phase 4 advanced features: T-junctions, landmark rooms, objective-oriented placement."""

    def setup_method(self):
        """Set up test environment."""
        self.game_map = GameMap(GameConfig.MAP_WIDTH, GameConfig.MAP_HEIGHT)
        self.level_generator = LevelGenerator(self.game_map)

    def _fill_walls(self):
        for x in range(GameConfig.MAP_WIDTH):
            for y in range(GameConfig.MAP_HEIGHT):
                self.game_map.walls.add((x, y))

    def test_find_corridor_intersections(self):
        """Test finding corridor intersection points."""
        # Create a cross-pattern of corridors
        for x in range(15, 25):
            self.level_generator.corridor_tiles.add((x, 20))
        for y in range(15, 25):
            self.level_generator.corridor_tiles.add((20, y))

        # Find intersections
        intersections = self.level_generator.corridor_generator.find_corridor_intersections()

        # Should find the center point (20, 20) as a 4-way intersection
        assert (20, 20) in intersections

    def test_expand_intersection_into_junction(self):
        """A 3x3 junction is carved from solid wall and gets a shadow in each corner."""
        self._fill_walls()
        self.level_generator.corridor_generator.expand_intersection_into_junction((20, 20), 3)

        for jx in range(19, 22):
            for jy in range(19, 22):
                assert (jx, jy) not in self.game_map.walls
                assert (jx, jy) in self.level_generator.corridor_tiles
        corners = {(19, 19), (21, 19), (19, 21), (21, 21)}
        assert self.game_map.blind_spots == corners
        assert (18, 20) in self.game_map.walls  # nothing outside the junction

    def test_create_landmark_rooms(self):
        """Seed 0 with five corner rooms builds a maze and a server core."""
        self._fill_walls()
        w, h = GameConfig.MAP_WIDTH, GameConfig.MAP_HEIGHT
        rooms = [(2, 2, 8, 8), (w - 10, 2, 6, 6), (2, h - 10, 6, 6), (w - 10, h - 10, 6, 6)]
        rooms.append((w // 2 - 3, 2, 6, 4))
        random.seed(0)

        landmark_rooms = self.level_generator.advanced_generator.create_landmark_rooms(1, rooms)

        assert [lm["type"] for lm in landmark_rooms] == ["maze", "server_core"]
        for landmark in landmark_rooms:
            assert {"type", "room", "position", "description"} <= set(landmark)

    def test_no_landmarks_with_fewer_than_five_rooms(self):
        rooms = [(2, 2, 8, 8)]
        assert self.level_generator.advanced_generator.create_landmark_rooms(1, rooms) == []

    def test_create_server_core_landmark(self):
        """The server core is carved at the map centre when the space is free."""
        self._fill_walls()
        landmark = self.level_generator.advanced_generator.create_server_core_landmark([], 1)

        assert landmark is not None
        assert landmark["type"] == "server_core"
        cx, cy = GameConfig.MAP_WIDTH // 2, GameConfig.MAP_HEIGHT // 2
        assert landmark["position"] == (cx, cy)
        assert landmark["room"] == (cx - 5, cy - 5, 10, 10)

    def test_server_core_refuses_an_occupied_centre(self):
        cx, cy = GameConfig.MAP_WIDTH // 2, GameConfig.MAP_HEIGHT // 2
        taken = [(cx - 2, cy - 2, 4, 4)]
        assert self.level_generator.advanced_generator.create_server_core_landmark(taken, 1) is None

    def test_create_vault_landmark(self):
        """A vault is built beside an edge room (seed 22222 has one)."""
        self.level_generator.generate_level(1, 22222)
        rooms = self.level_generator.last_generated_rooms

        landmark = self.level_generator.advanced_generator.create_vault_landmark(rooms)

        assert landmark is not None
        assert landmark["type"] == "vault"
        vx, vy, vw, vh = landmark["room"]
        assert (vw, vh) == (4, 4)
        assert landmark["position"] not in self.game_map.walls

    def test_vault_needs_an_edge_room(self):
        cx, cy = GameConfig.MAP_WIDTH // 2, GameConfig.MAP_HEIGHT // 2
        assert (
            self.level_generator.advanced_generator.create_vault_landmark([(cx, cy, 4, 4)]) is None
        )

    def test_create_arena_landmark(self):
        """On an empty map the arena is a carved 14x14 room."""
        self._fill_walls()
        landmark = self.level_generator.advanced_generator.create_arena_landmark([])

        assert landmark is not None
        assert landmark["type"] == "arena"
        x, y, w, h = landmark["room"]
        assert (w, h) == (14, 14)
        floor = sum(
            1
            for ax in range(x, x + w)
            for ay in range(y, y + h)
            if (ax, ay) not in self.game_map.walls
        )
        assert floor > 14 * 14 * 0.7  # open room, a little cover

    def test_get_high_traffic_positions(self):
        """Test identification of high-traffic positions."""
        # Generate a level
        self.level_generator.generate_level(1, 44444)
        floor_positions = self.level_generator.placement_generator.get_all_floor_positions()

        # Get high-traffic positions
        high_traffic = self.level_generator.placement_generator.get_high_traffic_positions(
            floor_positions
        )

        # Should find some high-traffic positions
        assert len(high_traffic) > 0

        # All should be valid floor positions
        for pos in high_traffic:
            assert pos not in self.game_map.walls

    def test_get_peripheral_positions(self):
        """Test identification of peripheral positions."""
        # Generate a level
        self.level_generator.generate_level(1, 55555)
        floor_positions = self.level_generator.placement_generator.get_all_floor_positions()

        # Get peripheral positions
        peripheral = self.level_generator.placement_generator.get_peripheral_positions(
            floor_positions
        )

        # Should find some peripheral positions (unless map is very small)
        # All should be valid floor positions
        for pos in peripheral:
            assert pos not in self.game_map.walls

    def test_get_shadow_adjacent_positions(self):
        """Test identification of shadow-adjacent positions."""
        # Generate a level
        self.level_generator.generate_level(1, 66666)
        floor_positions = self.level_generator.placement_generator.get_all_floor_positions()

        # Get shadow-adjacent positions
        shadow_adjacent = self.level_generator.placement_generator.get_shadow_adjacent_positions(
            floor_positions
        )

        # Should find some shadow-adjacent positions if shadows exist
        if len(self.game_map.blind_spots) > 0:
            assert len(shadow_adjacent) > 0

        # All should be valid floor positions
        for pos in shadow_adjacent:
            assert pos not in self.game_map.walls

    def test_objective_oriented_placement(self):
        """Test that objective-oriented placement works in full level generation."""
        # Generate a level with landmarks
        self.level_generator.generate_level(1, 88888)

        # Should have placed nodes
        assert len(self.game_map.cooling_nodes) > 0
        assert len(self.game_map.cpu_recovery_nodes) > 0
        assert len(self.game_map.ghost_nodes) > 0

        # All nodes should be on floor
        for node in self.game_map.cooling_nodes:
            assert node not in self.game_map.walls

        for node in self.game_map.cpu_recovery_nodes:
            assert node not in self.game_map.walls

        for node in self.game_map.ghost_nodes:
            assert node not in self.game_map.walls

    def test_landmark_rooms_stored_correctly(self):
        """Full generation keeps its landmarks for item placement (seed 6 makes some)."""
        self.level_generator.generate_level(1, 6)

        landmark_rooms = self.level_generator._landmark_rooms
        assert landmark_rooms
        for landmark in landmark_rooms:
            assert {"type", "room", "position", "description"} <= set(landmark)

    def test_phase4_deterministic(self):
        """Test that Phase 4 features maintain deterministic generation."""
        seed = 777777

        # Generate first level
        self.level_generator.generate_level(1, seed)
        first_walls = set(self.game_map.walls)
        first_shadows = set(self.game_map.blind_spots)
        first_cooling = set(self.game_map.cooling_nodes)
        first_gateway = self.game_map.gateway

        # Generate second level with same seed
        self.level_generator._clear_level_data()
        self.level_generator.generate_level(1, seed)
        second_walls = set(self.game_map.walls)
        second_shadows = set(self.game_map.blind_spots)
        second_cooling = set(self.game_map.cooling_nodes)
        second_gateway = self.game_map.gateway

        # Should be identical
        assert first_walls == second_walls
        assert first_shadows == second_shadows
        assert first_cooling == second_cooling
        assert first_gateway == second_gateway


class TestPhase5PolishFeatures:
    """Test Phase 5 polish features: curved corridors, defensive positions, item clustering, choke points, zones."""

    def setup_method(self):
        """Set up test environment."""
        self.game_map = GameMap(GameConfig.MAP_WIDTH, GameConfig.MAP_HEIGHT)
        self.level_generator = LevelGenerator(self.game_map)

    def _fill_walls(self):
        for x in range(GameConfig.MAP_WIDTH):
            for y in range(GameConfig.MAP_HEIGHT):
                self.game_map.walls.add((x, y))

    def test_bresenham_line_algorithm(self):
        """Test Bresenham's line algorithm produces correct line points."""
        # Test horizontal line
        points = self.level_generator.corridor_generator.bresenham_line(5, 5, 10, 5)
        assert len(points) == 6  # Should have 6 points (5 to 10 inclusive)
        assert (5, 5) in points
        assert (10, 5) in points

        # Test vertical line
        points = self.level_generator.corridor_generator.bresenham_line(5, 5, 5, 10)
        assert len(points) == 6
        assert (5, 5) in points
        assert (5, 10) in points

        # Test diagonal line
        points = self.level_generator.corridor_generator.bresenham_line(5, 5, 10, 10)
        assert len(points) >= 5  # Should have at least 5 points
        assert (5, 5) in points
        assert (10, 10) in points

    def test_curved_corridors_can_be_created(self):
        """Test that curved corridors can be created using Bresenham's algorithm."""
        # Fill map with walls
        for x in range(GameConfig.MAP_WIDTH):
            for y in range(GameConfig.MAP_HEIGHT):
                self.game_map.walls.add((x, y))

        # Create a curved corridor
        self.level_generator.corridor_generator.create_curved_corridor(10, 10, 20, 20, width=1)

        # Verify corridor exists (should carve from start to end)
        # Check that start and end points are not walls
        assert (10, 10) not in self.game_map.walls
        assert (20, 20) not in self.game_map.walls

        # Verify corridor tiles were tracked
        assert len(self.level_generator.corridor_tiles) > 0

    def test_defensive_positions_created(self):
        """Corner cover: walls on the L and a shadow in its corner."""
        self._fill_walls()
        self.level_generator.room_generator.carve_rectangular_room((15, 15, 10, 10))

        self.level_generator.tactical_generator.create_corner_cover_position(17, 17)

        assert {(17, 17), (18, 17), (17, 18)} <= self.game_map.walls
        assert (18, 18) in self.game_map.blind_spots
        assert (18, 18) not in self.game_map.walls

    def test_corner_cover_keeps_corridors_clear(self):
        self._fill_walls()
        self.level_generator.room_generator.carve_rectangular_room((15, 15, 10, 10))
        self.level_generator.corridor_tiles.add((18, 17))

        self.level_generator.tactical_generator.create_corner_cover_position(17, 17)

        assert (18, 17) not in self.game_map.walls
        assert (17, 17) in self.game_map.walls

    def test_loot_rooms_identified(self):
        """Test that loot rooms are correctly identified and stored."""
        self.level_generator.generate_level(1, 12345)

        # Loot room positions should be populated
        assert hasattr(self.game_map, "loot_room_positions")
        assert isinstance(self.game_map.loot_room_positions, set)

        # Should have some loot room positions (20% of rooms)
        # With typical 12-15 rooms, should have at least a few positions
        if len(self.level_generator.last_generated_rooms) > 5:
            assert len(self.game_map.loot_room_positions) > 0

    def _carve_corridor(self, xs, ys):
        self._fill_walls()
        for x in xs:
            for y in ys:
                self.game_map.walls.discard((x, y))
                self.level_generator.corridor_tiles.add((x, y))

    def test_choke_points_narrow_corridors(self):
        """Narrowing a 3-wide horizontal corridor walls in its side tiles."""
        self._carve_corridor(range(10, 20), range(24, 27))

        self.level_generator.tactical_generator.narrow_corridor_at_position((15, 25))

        assert {(15, 24), (15, 26)} <= self.game_map.walls
        assert (15, 25) not in self.game_map.walls
        assert (15, 24) not in self.level_generator.corridor_tiles

    def test_choke_point_narrows_vertical_corridor(self):
        self._carve_corridor(range(24, 27), range(10, 20))

        self.level_generator.tactical_generator.narrow_corridor_at_position((25, 15))

        assert {(24, 15), (26, 15)} <= self.game_map.walls
        assert (25, 15) not in self.game_map.walls

    def test_choke_point_narrows_two_wide_corridor_to_one(self):
        self._carve_corridor(range(10, 20), range(24, 26))

        self.level_generator.tactical_generator.narrow_corridor_at_position((15, 24))

        assert (15, 25) in self.game_map.walls
        assert (15, 24) not in self.game_map.walls

    def test_choke_point_leaves_one_wide_corridor_alone(self):
        self._carve_corridor(range(10, 20), [25])
        walls_before = set(self.game_map.walls)

        self.level_generator.tactical_generator.narrow_corridor_at_position((15, 25))

        assert self.game_map.walls == walls_before

    def test_choke_point_does_not_wall_tile_with_floor_behind_it(self):
        """A side tile with open floor behind it may be a doorway, so it stays open."""
        self._carve_corridor(range(10, 20), range(24, 27))
        self.game_map.walls.discard((15, 27))  # opening below the corridor

        self.level_generator.tactical_generator.narrow_corridor_at_position((15, 25))

        assert (15, 26) not in self.game_map.walls
        assert (15, 24) in self.game_map.walls

    def test_generated_levels_contain_choke_points(self):
        """With the config's choke_point_count above 0, real levels get narrowed corridors."""
        from rsp.level.tactical import TacticalGenerator

        calls = []
        original = TacticalGenerator.narrow_corridor_at_position

        def recording(self, position):
            walls_before = len(self.game_map.walls)
            original(self, position)
            calls.append(len(self.game_map.walls) - walls_before)

        with patch.object(TacticalGenerator, "narrow_corridor_at_position", recording):
            for seed in range(10):
                self.level_generator.generate_level(1, seed)

        assert calls, "create_choke_points never ran"
        assert sum(calls) > 0, "no choke point added a wall in 10 levels"

    def test_map_zones_created(self):
        """Test that map zones are created with correct structure."""
        zones = self.level_generator.advanced_generator.create_map_zones()

        # Should create configured number of zones
        zone_count = GameConfig._get_required("room_generation.zone_count")
        assert len(zones) == zone_count

        # Each zone should have type and bounds
        for zone in zones:
            assert "type" in zone
            assert "bounds" in zone
            assert zone["type"] in ["linear", "open", "mixed"]

    def test_zone_assignment_for_rooms(self):
        """A room belongs to the zone holding its centre row."""
        zones = [
            {"type": "linear", "bounds": (0, 0, GameConfig.MAP_WIDTH, 10)},
            {"type": "open", "bounds": (0, 10, GameConfig.MAP_WIDTH, 20)},
            {"type": "mixed", "bounds": (0, 20, GameConfig.MAP_WIDTH, 30)},
        ]
        get_zone = self.level_generator.advanced_generator.get_zone_for_room

        assert get_zone((10, 2, 5, 5), zones) == "linear"  # centre y 4
        assert get_zone((10, 8, 5, 4), zones) == "open"  # centre y 10, boundary
        assert get_zone((10, 22, 5, 5), zones) == "mixed"
        assert get_zone((10, 40, 5, 5), zones) == "linear"  # past every zone: first one
        assert get_zone((10, 40, 5, 5), []) == "open"

    def test_corridor_width_variation_phase5(self):
        """Test that curved corridors respect width parameter."""
        for x in range(GameConfig.MAP_WIDTH):
            for y in range(GameConfig.MAP_HEIGHT):
                self.game_map.walls.add((x, y))

        # Create corridors with different widths
        self.level_generator.corridor_generator.create_curved_corridor(10, 10, 15, 15, width=1)
        narrow_count = len(self.level_generator.corridor_tiles)

        self.level_generator.corridor_tiles.clear()
        for x in range(GameConfig.MAP_WIDTH):
            for y in range(GameConfig.MAP_HEIGHT):
                self.game_map.walls.add((x, y))

        self.level_generator.corridor_generator.create_curved_corridor(10, 10, 15, 15, width=3)
        wide_count = len(self.level_generator.corridor_tiles)

        # Wider corridor should have more tiles
        assert wide_count > narrow_count


if __name__ == "__main__":
    pytest.main([__file__])
