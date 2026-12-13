"""
Unit tests for pixel-art tile handling in graphics mode.

Covers the pure helpers in rsp.rendering.terrain_tiles (resampling, floor
variant choice, wall joins) and the TileManager parts that use them
(compact-size files, floor variants and wall faces from graphics_tiles.json).
"""

import json
import os
from unittest.mock import Mock

import numpy as np
import pytest
from PIL import Image

from rsp.core.config import GameSettings
from rsp.rendering.terrain_tiles import (
    compose_wall,
    pick_floor_variant,
    scale_pixels,
    wall_join_key,
)
from rsp.rendering.tiles import TileManager

GRAPHICS_DIR = "graphics"


def _tiles_json():
    with open("graphics_tiles.json", encoding="utf-8") as f:
        return json.load(f)


class TestScalePixels:
    def test_same_size_is_unchanged(self):
        rng = np.random.default_rng(0)
        arr = rng.integers(0, 256, (64, 64, 4), dtype=np.uint8)
        out = scale_pixels(Image.fromarray(arr), 64, 64)
        assert np.array_equal(out, arr)

    def test_small_pixel_art_scales_without_new_colours(self):
        """A 64 px source shown at 48 px must not blend colours (nearest neighbour)."""
        arr = np.zeros((64, 64, 4), np.uint8)
        arr[::2, :, :] = (255, 0, 0, 255)
        arr[1::2, :, :] = (0, 0, 255, 255)
        out = scale_pixels(Image.fromarray(arr), 48, 48)
        assert out.shape == (48, 48, 4)
        colours = {tuple(c) for c in out.reshape(-1, 4)}
        assert colours <= {(255, 0, 0, 255), (0, 0, 255, 255)}

    def test_large_source_still_downscales(self):
        arr = np.full((512, 512, 4), 200, np.uint8)
        out = scale_pixels(Image.fromarray(arr), 64, 64)
        assert out.shape == (64, 64, 4)


class TestPickFloorVariant:
    def test_deterministic(self):
        weights = [10, 4, 1, 1]
        assert pick_floor_variant(5, 7, weights) == pick_floor_variant(5, 7, weights)

    def test_in_range_and_follows_weights(self):
        weights = [10, 4, 1, 1]
        picks = [pick_floor_variant(x, y, weights) for x in range(60) for y in range(60)]
        counts = [picks.count(i) for i in range(len(weights))]
        assert all(0 <= p < len(weights) for p in picks)
        assert all(c > 0 for c in counts), "every variant should appear on a 60x60 map"
        assert counts[0] > counts[1] > counts[2] * 2

    def test_single_weight_always_zero(self):
        assert {pick_floor_variant(x, y, [1]) for x in range(20) for y in range(20)} == {0}

    def test_rejects_empty_or_non_positive_weights(self):
        with pytest.raises(ValueError):
            pick_floor_variant(0, 0, [])
        with pytest.raises(ValueError):
            pick_floor_variant(0, 0, [3, 0])


class TestWallJoins:
    @staticmethod
    def _grid(rows):
        def is_wall(x, y):
            if not (0 <= y < len(rows) and 0 <= x < len(rows[0])):
                return True
            return rows[y][x] == "#"

        return is_wall

    def test_wall_above_floor_is_open_below(self):
        is_wall = self._grid(["###", "#..", "#.."])
        key = wall_join_key(1, 0, is_wall)
        assert key == (True, False, False, False)  # floor below, wall above/left/right

    def test_pillar_open_on_all_sides(self):
        is_wall = self._grid([".....", "..#..", "....."])
        assert wall_join_key(2, 1, is_wall) == (True, True, True, True)

    def test_solid_wall_has_no_openings(self):
        is_wall = self._grid(["###", "###", "###"])
        assert wall_join_key(1, 1, is_wall) == (False, False, False, False)

    def test_compose_with_no_openings_is_the_top(self):
        top = np.full((8, 8, 4), 10, np.uint8)
        face = np.full((3, 8, 4), 99, np.uint8)
        out = compose_wall(top, face, (False, False, False, False), (0, 255, 255))
        assert np.array_equal(out, top)

    def test_compose_floor_below_puts_face_at_bottom(self):
        top = np.full((8, 8, 4), 10, np.uint8)
        face = np.full((3, 8, 4), 99, np.uint8)
        out = compose_wall(top, face, (True, False, False, False), (0, 255, 255))
        assert np.array_equal(out[5:], face)
        assert np.array_equal(out[:5], top[:5])

    def test_compose_edges_stop_above_face(self):
        top = np.full((8, 8, 4), 10, np.uint8)
        face = np.full((3, 8, 4), 99, np.uint8)
        out = compose_wall(top, face, (True, True, True, True), (0, 255, 255))
        assert tuple(out[0, 4, :3]) == (0, 255, 255)  # top edge
        assert tuple(out[2, 0, :3]) == (0, 255, 255)  # left edge
        assert tuple(out[2, 7, :3]) == (0, 255, 255)  # right edge
        assert tuple(out[6, 0, :3]) == (99, 99, 99)  # face rows keep the face
        assert out[0, 4, 3] == 255

    def test_compose_does_not_change_inputs(self):
        top = np.full((8, 8, 4), 10, np.uint8)
        face = np.full((3, 8, 4), 99, np.uint8)
        compose_wall(top, face, (True, True, True, True), (0, 255, 255))
        assert np.all(top == 10) and np.all(face == 99)


class TestPixelArtConfig:
    """graphics_tiles.json and the files it names for the pixel-art set."""

    def test_floor_variants_configured_and_present(self):
        floor = _tiles_json()["terrain"]["floor"]
        assert floor["variants"], "floor needs at least one variant"
        for v in floor["variants"]:
            assert v["weight"] > 0
            assert os.path.exists(os.path.join(GRAPHICS_DIR, v["file"]))
            assert os.path.exists(os.path.join(GRAPHICS_DIR, v["file_compact"]))

    def test_wall_face_and_edge_configured(self):
        wall = _tiles_json()["terrain"]["wall"]
        assert os.path.exists(os.path.join(GRAPHICS_DIR, wall["face"]))
        assert os.path.exists(os.path.join(GRAPHICS_DIR, wall["face_compact"]))
        assert len(wall["edge_color"]) == 3

    def test_compact_files_exist_and_sizes_match(self):
        data = _tiles_json()
        entries = [data["player"]] + [
            e
            for cat in ("enemies", "terrain", "items", "special")
            for k, e in data[cat].items()
            if not k.startswith("_") and isinstance(e, dict)
        ]
        checked = 0
        for e in entries:
            if "file_compact" not in e:
                continue
            with Image.open(os.path.join(GRAPHICS_DIR, e["file"])) as big:
                assert big.size == (64, 64), e["file"]
            with Image.open(os.path.join(GRAPHICS_DIR, e["file_compact"])) as small:
                assert small.size == (48, 48), e["file_compact"]
            checked += 1
        assert checked >= 20, "the pixel-art set should give compact files for its sprites"


class TestTileManagerPixelArt:
    @staticmethod
    def _manager(ui_scale):
        ctx = Mock()
        ctx.sdl_renderer = Mock()
        ctx.sdl_window = None
        settings = GameSettings()
        settings.graphics_mode = "graphics"
        settings.ui_scale = ui_scale
        return TileManager(ctx, settings)

    def test_compact_mode_uses_compact_file(self):
        tm = self._manager("compact")
        entry = tm.tile_mappings["player"]
        assert tm._get_sprite_filename("player") == entry["file_compact"]

    def test_normal_mode_uses_full_size_file(self):
        tm = self._manager("normal")
        assert tm._get_sprite_filename("player") == tm.tile_mappings["player"]["file"]

    def test_floor_variant_files_follow_ui_scale(self):
        compact = self._manager("compact")
        files = compact.floor_variant_files()
        assert files and all(
            f == v["file_compact"]
            for f, v in zip(files, compact.tile_mappings["terrain"]["floor"]["variants"])
        )

    def test_wall_pixels_compose_at_tile_size(self):
        tm = self._manager("normal")
        pixels = tm.wall_pixels((True, True, False, False))
        assert pixels.shape == (tm.tile_height, tm.tile_width, 4)
        edge = tuple(tm.tile_mappings["terrain"]["wall"]["edge_color"])
        assert tuple(pixels[0, tm.tile_width // 2, :3]) == edge
