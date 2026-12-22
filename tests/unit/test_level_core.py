#!/usr/bin/env python3
"""
Unit tests for core Level Generation functionality.
Tests basic level generation, room creation, special tile placement, and error handling.
"""


import pytest

from rsp.core.config import GameConfig
from rsp.level.generator import LevelGenerator
from rsp.level.map import GameMap


class TestLevelGenerator:
    """Test the LevelGenerator class functionality."""

    def setup_method(self):
        """Set up test environment."""
        self.game_map = GameMap(GameConfig.MAP_WIDTH, GameConfig.MAP_HEIGHT)
        self.level_generator = LevelGenerator(self.game_map)

    def test_transparency_matches_walls_after_regeneration(self):
        """FOV must see the new level's walls, not a cache from the previous one."""
        self.level_generator.generate_level(1, 12345)
        self.game_map._get_transparency_map()  # warm the cache with level A
        self.level_generator.generate_level(1, 54321)

        transparency = self.game_map._get_transparency_map()
        for y in range(self.game_map.height):
            for x in range(self.game_map.width):
                assert transparency[y, x] == ((x, y) not in self.game_map.walls)


class TestRoomGeneration:
    """Test room generation algorithms."""

    def setup_method(self):
        """Set up test environment."""
        self.game_map = GameMap(GameConfig.MAP_WIDTH, GameConfig.MAP_HEIGHT)
        self.level_generator = LevelGenerator(self.game_map)

    def test_room_generation_produces_rooms(self):
        """Test that room generation produces actual rooms."""
        # Generate a level and check for room-like structures
        self.level_generator.generate_level(1, 12345)

        # Find open areas (potential rooms)
        open_areas = []
        for x in range(1, GameConfig.MAP_WIDTH - 1):
            for y in range(1, GameConfig.MAP_HEIGHT - 1):
                if (x, y) not in self.game_map.walls:
                    # Check if surrounded by floor (room interior)
                    neighbors = [(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)]
                    open_neighbors = sum(
                        1 for nx, ny in neighbors if (nx, ny) not in self.game_map.walls
                    )
                    if open_neighbors >= 3:  # Likely inside a room
                        open_areas.append((x, y))

        # Should have some open room areas
        assert len(open_areas) > 10

    def test_corridors_connect_areas(self):
        """Test that corridors connect different areas."""
        self.level_generator.generate_level(1, 12345)

        # Find corridor-like structures (single-width passages)
        corridors = []
        for x in range(1, GameConfig.MAP_WIDTH - 1):
            for y in range(1, GameConfig.MAP_HEIGHT - 1):
                if (x, y) not in self.game_map.walls:
                    # Check if it's a narrow passage
                    wall_neighbors = sum(
                        1
                        for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]
                        if (x + dx, y + dy) in self.game_map.walls
                    )
                    if wall_neighbors >= 2:  # Narrow passage
                        corridors.append((x, y))

        # Should have some corridor structures
        assert len(corridors) > 5


class TestSpecialTilePlacement:
    """Test special tile placement algorithms."""

    def setup_method(self):
        """Set up test environment."""
        self.game_map = GameMap(GameConfig.MAP_WIDTH, GameConfig.MAP_HEIGHT)
        self.level_generator = LevelGenerator(self.game_map)

    def test_no_overlapping_special_tiles(self):
        """Nodes and the gateway never share a tile (generator-placed tiles only)."""
        self.level_generator.generate_level(1, 12345)

        groups = [
            set(self.game_map.cooling_nodes),
            set(self.game_map.cpu_recovery_nodes),
            set(self.game_map.ghost_nodes),
            {(self.game_map.gateway.x, self.game_map.gateway.y)},
        ]
        assert all(groups[:3]), "level 1 places every node type"
        total = sum(len(g) for g in groups)
        assert len(set().union(*groups)) == total


class TestLevelProgression:
    """Test level progression and difficulty scaling."""

    def setup_method(self):
        """Set up test environment."""
        self.game_map = GameMap(GameConfig.MAP_WIDTH, GameConfig.MAP_HEIGHT)
        self.level_generator = LevelGenerator(self.game_map)


class TestLevelGenerationErrorHandling:
    """Test error handling in level generation."""

    def setup_method(self):
        """Set up test environment."""
        self.game_map = GameMap(GameConfig.MAP_WIDTH, GameConfig.MAP_HEIGHT)
        self.level_generator = LevelGenerator(self.game_map)

    def test_invalid_level_numbers(self):
        """Test level generation handles invalid level numbers."""
        # Test with level 1 (should work) - smoke test
        self.level_generator.generate_level(1, 12345)

        # Test with level 0 (prologue) - should work now
        self.level_generator.generate_level(0, 12345)

        # Test negative level - this may crash, which is acceptable behavior
        # since the game doesn't expect negative levels
        with pytest.raises(KeyError):
            self.level_generator.generate_level(-1, 12345)  # Level -1 should fail

        # Test very high level - this may also crash, which is acceptable
        with pytest.raises(KeyError):
            self.level_generator.generate_level(999, 12345)

    def test_extreme_seeds(self):
        """Test level generation handles extreme seed values."""
        extreme_seeds = [0, -1, 2**31 - 1, -(2**31)]

        for seed in extreme_seeds:
            # Each seed should generate a valid level without crashing
            self.level_generator.generate_level(1, seed)

    def test_small_map_generation(self):
        """Test level generation on very small maps."""
        small_map = GameMap(10, 10)  # Very small map
        small_generator = LevelGenerator(small_map)

        # Should not crash even with small map
        small_generator.generate_level(1, 12345)

        # Should still place gateway
        assert small_map.gateway is not None


if __name__ == "__main__":
    pytest.main([__file__])
