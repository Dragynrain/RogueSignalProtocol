"""
Tests for the floor glow drawn under sprites in graphics mode.

Pure functions in rsp.rendering.sprite_glow (colour pick, glow image, where it
is drawn) and the TileManager part that builds a glow from a sprite file.
"""

import json
from unittest.mock import Mock

import numpy as np

from rsp.core.config import GameSettings
from rsp.rendering.sprite_glow import glow_color, glow_dest, glow_pixels, glow_pulse
from rsp.rendering.tiles import TileManager

NAVY = (16, 20, 48)
CYAN = (40, 230, 250)


def _sprite(size=64, box=(24, 24, 40, 40), color=CYAN):
    """A transparent tile with one opaque square of the given colour."""
    s = np.zeros((size, size, 4), np.uint8)
    x0, y0, x1, y1 = box
    s[y0:y1, x0:x1, :3] = color
    s[y0:y1, x0:x1, 3] = 255
    return s


class TestGlowColor:
    def test_picks_the_saturated_colour_over_outline_and_core(self):
        s = _sprite(color=NAVY)  # dark outline everywhere
        s[27:37, 27:37, :3] = CYAN  # coloured body
        s[31:33, 31:33, :3] = (255, 255, 255)  # small white core
        r, g, b = glow_color(s)
        assert b > 200 and g > 180 and r < 100

    def test_white_sprite_glows_white(self):
        assert glow_color(_sprite(color=(240, 240, 240))) == (255, 255, 255)

    def test_empty_sprite_glows_white(self):
        assert glow_color(np.zeros((64, 64, 4), np.uint8)) == (255, 255, 255)


class TestGlowPixels:
    def test_size_includes_margin_on_every_side(self):
        out = glow_pixels(_sprite(), CYAN, margin=16, sigma=5, peak_alpha=120)
        assert out.shape == (96, 96, 4)

    def test_colour_and_peak_alpha(self):
        out = glow_pixels(_sprite(), CYAN, margin=16, sigma=5, peak_alpha=120)
        assert out[..., 3].max() == 120
        lit = out[..., 3] > 0
        assert np.all(out[lit][:, :3] == CYAN)

    def test_glow_reaches_past_the_sprite_and_fades_out(self):
        out = glow_pixels(_sprite(), CYAN, margin=16, sigma=5, peak_alpha=120)
        # sprite spans 24..40 in the tile, 40..56 in the padded image
        assert out[48, 58, 3] > 0, "just outside the sprite edge is lit"
        assert out[0, 0, 3] == 0, "the far corner is dark"

    def test_bottom_anchored_sprite_glow_is_not_cut_at_the_tile_edge(self):
        out = glow_pixels(_sprite(box=(24, 48, 40, 64)), CYAN, margin=16, sigma=5, peak_alpha=120)
        assert out[16 + 64 + 2, 48, 3] > 0, "glow spills below the tile"

    def test_hollow_sprite_stays_dark_inside(self):
        ring = _sprite(box=(16, 16, 48, 48))
        ring[20:44, 20:44] = 0  # a hollow frame, like the wireframe patrol
        out = glow_pixels(ring, CYAN, margin=16, sigma=5, peak_alpha=120)
        assert out[16 + 32, 16 + 32, 3] == 0, "the hole inside the frame gets no glow"

    def test_halo_is_brightest_at_the_edge(self):
        out = glow_pixels(_sprite(), CYAN, margin=16, sigma=5, peak_alpha=120)
        # sprite spans 40..56 in the padded image; 56 is the first pixel outside
        assert out[48, 56, 3] >= 100
        assert out[48, 56, 3] > out[48, 62, 3] > out[48, 70, 3]

    def test_does_not_change_the_sprite(self):
        s = _sprite()
        before = s.copy()
        glow_pixels(s, CYAN, margin=16, sigma=5, peak_alpha=120)
        assert np.array_equal(s, before)


class TestGlowDest:
    def test_expands_the_tile_rect_by_the_margin(self):
        assert glow_dest((100, 200, 64, 64), 16) == (84, 184, 96, 96)


class TestGlowPulse:
    def test_stays_between_low_and_full(self):
        values = [glow_pulse(t / 10, 3, 4, hz=0.5, low=0.6) for t in range(100)]
        assert min(values) >= 0.6 and max(values) <= 1.0
        assert max(values) - min(values) > 0.3, "it actually breathes"

    def test_neighbours_are_out_of_step(self):
        a = [glow_pulse(t / 10, 3, 4, hz=0.5, low=0.6) for t in range(20)]
        b = [glow_pulse(t / 10, 4, 4, hz=0.5, low=0.6) for t in range(20)]
        assert a != b

    def test_same_time_and_place_same_value(self):
        assert glow_pulse(12.3, 5, 6, hz=0.5, low=0.6) == glow_pulse(12.3, 5, 6, hz=0.5, low=0.6)

    def test_zero_hz_turns_it_off(self):
        assert all(glow_pulse(t, 1, 2, hz=0, low=0.6) == 1.0 for t in (0, 0.7, 5))


class TestGlowConfig:
    def test_glow_settings_present(self):
        with open("graphics_tiles.json", encoding="utf-8") as f:
            glow = json.load(f)["glow"]
        assert 0 < glow["peak_alpha"] <= 255
        assert 0 < glow["sigma"] < 0.5
        assert 0 < glow["margin"] < 1
        assert glow["pulse_hz"] >= 0
        assert 0 < glow["pulse_low"] <= 1


class TestTileManagerGlow:
    @staticmethod
    def _manager():
        ctx = Mock()
        ctx.sdl_renderer = Mock()
        ctx.sdl_window = None
        settings = GameSettings()
        settings.graphics_mode = "graphics"
        settings.ui_scale = "normal"
        return TileManager(ctx, settings)

    def test_glow_pixels_size_follows_tile_and_margin(self):
        tm = self._manager()
        margin = tm.glow_margin()
        assert margin == round(tm.tile_width * tm.tile_mappings["glow"]["margin"])
        pixels = tm.glow_pixels("player")
        assert pixels.shape == (tm.tile_height + 2 * margin, tm.tile_width + 2 * margin, 4)

    def test_player_glow_is_cyan(self):
        pixels = TestTileManagerGlow._manager().glow_pixels("player")
        lit = pixels[..., 3] > 0
        r, g, b = (int(c) for c in pixels[lit][0, :3])
        assert b > r and g > r, "the player is a cyan diamond"

    def test_tintable_sprite_glow_is_white(self):
        pixels = TestTileManagerGlow._manager().glow_pixels("exploit")
        lit = pixels[..., 3] > 0
        assert np.all(pixels[lit][:, :3] == 255), "tintable glows take the tint at draw time"


class TestRendererDrawsGlow:
    """render_sprites_layer draws each sprite's glow, grown by the margin, just before it."""

    @staticmethod
    def _render():
        from rsp.core.engine import GameEngine
        from rsp.rendering.graphics import GraphicsMapRenderer

        settings = GameSettings()
        settings.graphics_mode = "graphics"
        tm = Mock()
        tm.tile_width = tm.tile_height = 32
        tm.glow_margin = Mock(return_value=8)
        tm.tile_mappings = {"glow": {"pulse_hz": 0.5, "pulse_low": 0.6, "pickup_tint": [200, 200, 200]}}
        with open("graphics_tiles.json", encoding="utf-8") as f:
            data = json.load(f)
        tm.tile_mappings["overlays"] = data["overlays"]
        tm.mood = lambda name: data["moods"][name]
        sprites, glows = {}, {}
        tm.get_tile = lambda name, fail_silently=False: sprites.setdefault(name, Mock(name=name))
        tm.get_glow = lambda name, white=False: glows.setdefault(name, Mock(name=f"glow#{name}"))
        tm.get_animated_tile = lambda name, t, x, y: tm.get_tile(name)
        tm.is_tintable = Mock(return_value=False)
        ctx = Mock()
        ctx.sdl_window.size = (1280, 800)
        renderer = GraphicsMapRenderer(tile_manager=tm, context=ctx, settings=settings)
        renderer._get_tile_dimensions = Mock(return_value=(None, None))
        renderer._get_sdl_window_dimensions = Mock(return_value=(None, None))
        engine = GameEngine(sound_manager=Mock(), settings=settings)
        renderer.render_sprites_layer(engine)
        return ctx.sdl_renderer.copy.call_args_list, sprites, glows

    def test_player_glow_drawn_right_before_player(self):
        calls, sprites, glows = self._render()
        textures = [c.args[0] for c in calls]
        i = textures.index(sprites["player"])
        assert textures[i - 1] is glows["player"]

    def test_glow_dest_is_the_tile_rect_grown_by_the_margin(self):
        calls, sprites, glows = self._render()
        by_texture = {id(c.args[0]): c.kwargs["dest"] for c in calls}
        x, y, w, h = by_texture[id(sprites["player"])]
        assert by_texture[id(glows["player"])] == (x - 8, y - 8, w + 16, h + 16)

    def test_glow_alpha_breathes_within_the_configured_range(self):
        calls, sprites, glows = self._render()
        alpha = glows["player"].alpha_mod
        assert isinstance(alpha, int) and round(255 * 0.6) <= alpha <= 255
