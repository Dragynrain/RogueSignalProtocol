"""
Blind spots in graphics mode get a dithered edge where they meet floor, so they
read as a soft pool of shadow instead of a hard purple square.
"""

import numpy as np

from rsp.rendering.terrain_tiles import blind_join_key, compose_blind_spot

BLIND = np.zeros((16, 16, 4), np.uint8)
BLIND[..., :3] = (100, 40, 170)
BLIND[..., 3] = 255
FLOOR = np.zeros((16, 16, 4), np.uint8)
FLOOR[..., :3] = (10, 12, 32)
FLOOR[..., 3] = 255


def _is_floor(tile):
    return np.all(tile[..., :3] == FLOOR[..., :3], axis=-1)


class TestBlindJoinKey:
    def test_floor_sides_are_open_blind_and_wall_sides_closed(self):
        blind = {(5, 5), (5, 6)}
        walls = {(4, 5)}
        key = blind_join_key(
            5, 5, lambda x, y: (x, y) in blind, lambda x, y: (x, y) in walls
        )
        # (floor below, floor above, floor left, floor right)
        assert key == (False, True, False, True)


class TestComposeBlindSpot:
    def test_closed_on_all_sides_is_the_plain_blind_tile(self):
        out = compose_blind_spot(BLIND, FLOOR, (False, False, False, False), band=4)
        assert np.array_equal(out, BLIND)

    def test_open_side_dithers_into_floor_and_centre_stays_blind(self):
        out = compose_blind_spot(BLIND, FLOOR, (False, True, False, False), band=4)
        floor = _is_floor(out)
        assert floor[:2].mean() > floor[2:4].mean() > 0, "more floor at the open edge, fading inward"
        assert not floor[4:].any(), "past the band it is all blind spot"
        assert not floor[:, 0][8:].any()

    def test_only_blind_and_floor_colours(self):
        out = compose_blind_spot(BLIND, FLOOR, (True, True, True, True), band=4)
        is_blind = np.all(out[..., :3] == BLIND[..., :3], axis=-1)
        assert np.all(is_blind | _is_floor(out))

    def test_does_not_change_inputs(self):
        b = BLIND.copy()
        compose_blind_spot(b, FLOOR, (True, True, True, True), band=4)
        assert np.array_equal(b, BLIND)


class TestTileManagerBlindTile:
    @staticmethod
    def _manager():
        from unittest.mock import Mock

        from rsp.core.config import GameSettings
        from rsp.rendering.tiles import TileManager

        ctx = Mock()
        ctx.sdl_renderer = Mock()
        ctx.sdl_window = None
        settings = GameSettings()
        settings.graphics_mode = "graphics"
        settings.ui_scale = "normal"
        return TileManager(ctx, settings)

    def test_closed_key_is_the_plain_blind_spot_file(self):
        tm = self._manager()
        plain = tm._load_pixels(tm._file_for(tm.tile_mappings["terrain"]["blind_spot"]), tm.tile_width, tm.tile_height)
        assert np.array_equal(tm.blind_pixels((False, False, False, False)), plain)

    def test_open_key_mixes_in_floor(self):
        tm = self._manager()
        closed = tm.blind_pixels((False, False, False, False))
        opened = tm.blind_pixels((True, True, True, True))
        assert (closed != opened).any()

    def test_edge_band_configured(self):
        import json

        with open("graphics_tiles.json", encoding="utf-8") as f:
            band = json.load(f)["terrain"]["blind_spot"]["edge_band"]
        assert 0 < band < 0.5
