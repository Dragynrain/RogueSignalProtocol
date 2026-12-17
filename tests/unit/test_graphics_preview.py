"""
Graphics Preview menu: it opens on the sprites the game uses now, draws them by
the game renderer's own rules (halos, merged cones, small arrows), and the whole
preview fits its area at every window size.
"""

import os
from unittest.mock import Mock

import pytest

from rsp.core.config import GameSettings
from rsp.rendering.tiles import TileManager
from rsp.ui.menu_graphics_preview import LIVE, GraphicsPreviewMenu
from rsp.utils.colors import ColorManager


class Tex:
    """A texture stand-in that remembers where it came from."""

    def __init__(self, name):
        self.name = name
        self.color_mod = (255, 255, 255)
        self.alpha_mod = 255


def _menu(window=(1920, 1080), scale="normal"):
    settings = GameSettings()
    settings.graphics_mode = "graphics"
    settings.ui_scale = scale
    ctx = Mock()
    ctx.sdl_window.size = window
    ctx.sdl_renderer.output_size = window
    ctx.sdl_renderer.upload_texture = Mock(side_effect=lambda px: Tex("upload"))
    tm = TileManager(ctx, settings)
    menu = GraphicsPreviewMenu(ctx, settings, tm)
    draws = []
    ctx.sdl_renderer.copy = Mock(
        side_effect=lambda tex, dest=None, angle=0: draws.append((tex, dest, tex.color_mod, angle))
    )
    return menu, tm, ctx, draws


class TestLiveSpritesFirst:
    def test_every_entity_opens_on_the_sprite_the_game_uses(self):
        menu, *_ = _menu()
        assert all(v == LIVE for v in menu.selected_variants.values())
        assert all(variants[0] == LIVE for variants in menu.variants.values())

    def test_every_live_file_exists(self):
        menu, tm, *_ = _menu()
        for _, key, _ in menu.entity_types:
            assert os.path.exists(os.path.join(tm.graphics_dir, menu.variant_file(key))), key
        assert menu.variant_file("hunter") == tm.tile_mappings["enemies"]["Hunter"]["file"]

    def test_old_numbered_variants_stay_selectable(self):
        menu, *_ = _menu()
        assert 1 in menu.variants["hunter"]
        menu.selected_variants["hunter"] = 1
        assert menu.variant_file("hunter") == "hunter01.png"

    def test_blind_spots_are_listed(self):
        menu, *_ = _menu()
        assert len(menu.variants["blind_spot"]) > 1


class TestDrawnByTheGameRules:
    def test_player_stands_in_its_ring_at_the_preview_size(self):
        menu, tm, ctx, draws = _menu()
        ring = tm.get_player_ring()
        menu._render_preview_map(Mock())
        (dest,) = [d for tex, d, *_ in draws if tex is ring]
        tile = menu.preview_tile_size()
        assert tile < dest[2] < 2 * tile and dest[3] < tile

    def test_no_boxes_or_brackets_round_enemies(self):
        menu, tm, ctx, _ = _menu()
        menu.selected_variants.pop("storyfragment")  # the data fragment keeps its rainbow box
        menu._render_preview_map(Mock())
        ctx.sdl_renderer.draw_line.assert_not_called()

    @pytest.mark.parametrize("index,state", [(1, "alert"), (2, "hostile")])
    def test_alert_state_tints_the_enemy_halos(self, index, state):
        menu, tm, ctx, draws = _menu()
        menu.alert_color_index = index
        halo = tm.get_glow("Hunter", white=True)
        menu._render_preview_map(Mock())
        assert [tint for tex, _, tint, _ in draws if tex is halo] == [
            ColorManager.get_enemy_state_color(state)
        ]

    def test_unaware_enemy_keeps_its_own_halo(self):
        menu, tm, ctx, draws = _menu()
        own = tm.get_glow("Hunter")
        menu._render_preview_map(Mock())
        assert any(tex is own for tex, *_ in draws)

    @pytest.mark.parametrize("index,kind", [(0, None), (1, "alert"), (2, "hostile")])
    def test_enemies_carry_the_state_marker(self, index, kind):
        menu, tm, ctx, draws = _menu()
        menu.alert_color_index = index
        markers = {k: tm.get_state_marker(k) for k in ("alert", "hostile", "disabled")}
        menu._render_preview_map(Mock())
        shown = {k for k, tex in markers.items() if any(d[0] is tex for d in draws)}
        assert shown == ({kind} if kind else set())

    def test_arrows_are_smaller_than_a_tile_and_fade(self):
        menu, tm, ctx, draws = _menu()
        arrow = tm.get_tile("arrow")
        menu._render_preview_map(Mock())
        arrows = [(dest, tint) for tex, dest, tint, _ in draws if tex is arrow]
        scales = tm.tile_mappings["overlays"]["arrows"]["scale"]
        assert len(arrows) == 3
        assert [d[2] for d, _ in arrows] == [round(menu.preview_tile_size() * s) for s in scales]
        brightness = [sum(tint) for _, tint in arrows]
        assert brightness == sorted(brightness, reverse=True) and len(set(brightness)) == 3

    def test_cone_is_filled_once_per_tile(self):
        menu, tm, ctx, _ = _menu()
        menu.selected_variants.pop("storyfragment")
        menu._render_preview_map(Mock())
        rects = [c.args[0] for c in ctx.sdl_renderer.fill_rect.call_args_list]
        assert rects and len(rects) == len(set(rects))

    def test_old_variants_draw_too(self):
        menu, tm, ctx, draws = _menu()
        for key, variants in menu.variants.items():
            menu.selected_variants[key] = variants[-1]
        menu._render_preview_map(Mock())
        assert draws


class TestPreviewFits:
    @pytest.mark.parametrize(
        "window,scale",
        [
            ((1920, 1080), "normal"),
            ((1920, 1080), "compact"),
            ((1280, 800), "compact"),
            ((2560, 1440), "normal"),
        ],
    )
    def test_every_sprite_is_inside_the_transparent_area(self, window, scale):
        menu, tm, ctx, draws = _menu(window, scale)
        menu._render_preview_map(Mock())
        size = menu.preview_tile_size()
        x0 = window[0] * menu.preview_offset_x / 80
        y0 = window[1] * menu.preview_offset_y / 50
        x1 = x0 + window[0] * menu.preview_width / 80
        y1 = y0 + window[1] * menu.preview_height / 50
        tiles = [d for _, d, _, _ in draws if d[2] == size]
        assert tiles
        assert min(d[0] for d in tiles) >= int(x0) and min(d[1] for d in tiles) >= int(y0)
        assert max(d[0] + size for d in tiles) <= x1 + 1
        assert max(d[1] + size for d in tiles) <= y1 + 1
