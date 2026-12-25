"""
Graphics-mode overlay wiring: vision cones drawn under the sprites, one fill per
tile; enemy alert state shown by the halo, not by boxes.
"""

import json
from unittest.mock import Mock

import numpy as np
import pytest

from rsp.core.config import GameConfig, GameSettings
from rsp.entities.base import Colors, EnemyState, Position
from rsp.rendering.graphics import GraphicsMapRenderer
from rsp.rendering.tiles import TileManager
from rsp.utils.colors import ColorManager


def _renderer():
    settings = GameSettings()
    settings.graphics_mode = "graphics"
    tm = Mock()
    tm.tile_width = tm.tile_height = 32
    tm.glow_margin = Mock(return_value=8)
    with open("graphics_tiles.json", encoding="utf-8") as f:
        data = json.load(f)
    tm.tile_mappings = {"glow": data["glow"], "overlays": data["overlays"]}
    tm.mood = lambda name: data["moods"][name]
    sprites, glows = {}, {}
    tm.get_tile = lambda name, fail_silently=False: sprites.setdefault(name, Mock(name=name))
    tm.get_glow = lambda name, white=False: glows.setdefault(
        (name, white), Mock(name=f"glow#{name}#{white}")
    )
    tm.is_tintable = Mock(return_value=False)
    tm.get_animated_tile = lambda name, t, x, y: tm.get_tile(name)
    ctx = Mock()
    ctx.sdl_window.size = (1280, 800)
    r = GraphicsMapRenderer(tile_manager=tm, context=ctx, settings=settings)
    r._get_tile_dimensions = Mock(return_value=(None, None))
    r._get_sdl_window_dimensions = Mock(return_value=(None, None))
    return r, ctx, sprites, glows


@pytest.fixture
def engine():
    from rsp.core.engine import GameEngine

    settings = GameSettings()
    settings.graphics_mode = "graphics"
    game = GameEngine(sound_manager=Mock(), settings=settings)
    if game.dialogue_state.is_active():
        game.dialogue_state.close()
    game.enemy_manager.enemies.clear()
    px, py = game.player.x, game.player.y
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1)):
        p = Position(px + dx, py + dy)
        if game.game_map.is_valid_position(p) and not game.game_map.is_wall(p):
            enemy = game.enemy_manager.spawn_enemy(p, "hunter")
            enemy.state = EnemyState.HOSTILE
            break
    assert game.enemies, "test map needs a free tile next to the player"
    return game


class TestVisionConesUnderSprites:
    def test_overlay_layer_no_longer_draws_cones(self, engine):
        r, *_ = _renderer()
        r._render_vision_overlays = Mock()
        r._render_movement_prediction = Mock()
        r._render_targeting_cursor = Mock()
        r._render_hover_highlight = Mock()
        r.render_overlay_layer(engine)
        r._render_vision_overlays.assert_not_called()

    def test_cones_drawn_after_terrain_before_any_sprite(self, engine):
        r, ctx, sprites, glows = _renderer()
        copies_at_cones = []
        r._render_vision_overlays = Mock(
            side_effect=lambda *a, **k: copies_at_cones.append(
                len(ctx.sdl_renderer.copy.call_args_list)
            )
        )
        r.render_sprites_layer(engine)
        assert len(copies_at_cones) == 1
        textures = [c.args[0] for c in ctx.sdl_renderer.copy.call_args_list]
        first_sprite = min(
            textures.index(t) for t in [sprites["player"], *glows.values()] if t in textures
        )
        assert copies_at_cones[0] <= first_sprite

    def test_overlapping_cones_fill_each_tile_once(self, engine):
        r, ctx, *_ = _renderer()
        e1, e2 = Mock(), Mock()
        for e in (e1, e2):
            e.disabled_turns = 0
            e.state = EnemyState.UNAWARE
        engine.enemy_manager.enemies[:] = [e1, e2]
        engine.player.can_see_enemy = Mock(return_value=True)
        engine.player.is_invisible = Mock(return_value=False)
        r._enemy_vision_tiles = Mock(side_effect=[[(1, 1), (2, 1)], [(2, 1), (3, 1)]])
        r._is_in_viewport = Mock(return_value=True)
        r._world_to_console = Mock(side_effect=lambda x, y, c: (x, y))
        r._render_vision_overlays(engine, Position(0, 0), 8)
        rects = [c.args[0] for c in ctx.sdl_renderer.fill_rect.call_args_list]
        whole_tiles = [rect for rect in rects if rect[2:] == r._get_tile_rect(0, 0)[2:]]
        assert len(whole_tiles) == len(set(whole_tiles)) == 3


class TestAlertHalo:
    def test_hostile_enemy_halo_is_white_glow_tinted_hostile(self, engine):
        r, ctx, sprites, glows = _renderer()
        tints = []

        class Tex:
            def __setattr__(self, name, value):
                if name == "color_mod":
                    tints.append(value)
                object.__setattr__(self, name, value)

        r.tile_manager.get_glow = lambda name, white=False: glows.setdefault((name, white), Tex())
        r.render_sprites_layer(engine)
        assert ("Hunter", True) in glows, "a hostile enemy draws the white glow"
        assert ColorManager.get_enemy_state_color("hostile") in tints

    def test_unaware_enemy_keeps_its_coloured_glow(self, engine):
        r, ctx, sprites, glows = _renderer()
        engine.enemies[0].state = EnemyState.UNAWARE
        r.render_sprites_layer(engine)
        assert ("Hunter", False) in glows and ("Hunter", True) not in glows

    def test_no_outline_boxes_around_enemies_or_player(self, engine):
        r, ctx, *_ = _renderer()
        r.render_sprites_layer(engine)
        r._render_movement_prediction = Mock()
        r.render_overlay_layer(engine)
        ctx.sdl_renderer.draw_line.assert_not_called()
        assert not hasattr(r, "render_status_effects_layer")


class TestWhiteGlow:
    def test_white_glow_pixels_are_white(self):
        ctx = Mock()
        ctx.sdl_renderer = Mock()
        ctx.sdl_window = None
        settings = GameSettings()
        settings.graphics_mode = "graphics"
        settings.ui_scale = "normal"
        tm = TileManager(ctx, settings)
        px = tm.glow_pixels("Hunter", white=True)
        lit = px[..., 3] > 0
        assert lit.any() and np.all(px[lit][:, :3] == 255)


def test_state_colours_configured():
    for state in ("unaware", "alert", "hostile", "disabled"):
        assert len(ColorManager.get_enemy_state_color(state)) == 3


class TestTraceVignetteWiring:
    @staticmethod
    def _lines(engine, trace, window=(1920, 1080), tile=64):
        r, ctx, *_ = _renderer()
        r._get_sdl_window_dimensions = Mock(return_value=window)
        r.tile_manager.tile_width = r.tile_manager.tile_height = tile
        r._render_movement_prediction = Mock()
        engine.player.trace_level = trace
        r.render_overlay_layer(engine)
        return [c.args for c in ctx.sdl_renderer.draw_line.call_args_list]

    def test_no_frame_at_low_trace(self, engine):
        assert self._lines(engine, 10) == []

    @pytest.mark.parametrize(
        "window,tile",
        [((1920, 1080), 64), ((1920, 1080), 48), ((1280, 800), 48), ((2560, 1440), 64)],
    )
    def test_all_four_edges_are_inside_the_visible_map_view(self, engine, window, tile):
        """The side panels are opaque, so an edge past them is never seen."""
        lines = self._lines(engine, 100, window, tile)
        xs = [x for line in lines for x, _ in line]
        ys = [y for line in lines for _, y in line]
        right = window[0] * GameConfig.GAME_AREA_WIDTH() // GameConfig.SCREEN_WIDTH
        bottom = window[1] * GameConfig.PANEL_Y() // GameConfig.SCREEN_HEIGHT
        assert (min(xs), min(ys)) == (0, tile)
        assert (max(xs), max(ys)) == (right - 1, bottom - 1)


class TestArrowWiring:
    def test_arrows_drawn_smaller_than_the_tile(self, engine):
        r, ctx, sprites, _ = _renderer()
        r.tile_manager.tile_mappings["overlays"] = {
            "trace_vignette": {
                "start": 75,
                "max_alpha": 120,
                "pulse_hz": 0.8,
                "pulse_low": 0.6,
                "width": 0.25,
            },
            "arrows": {"scale": [0.5], "fade": [1.0, 0.6, 0.35], "lighten": 0, "dot": 0.1},
        }
        enemy = engine.enemies[0]
        free = [
            Position(enemy.x + dx, enemy.y + dy)
            for dx in (-1, 0, 1)
            for dy in (-1, 0, 1)
            if (dx, dy) != (0, 0)
        ]
        target = next(p for p in free if p != engine.player.position)
        engine.get_enemy_next_positions = Mock(return_value=[target])
        engine.player.can_see_enemy = Mock(return_value=True)
        r._render_movement_prediction(engine, r._calculate_camera_offset(engine.player, engine), 8)
        arrow_calls = [
            c for c in ctx.sdl_renderer.copy.call_args_list if c.args[0] is sprites["arrow"]
        ]
        assert arrow_calls
        x, y, w, h = arrow_calls[0].kwargs["dest"]
        tx, ty, tw, th = r._get_tile_rect(
            *r._world_to_console(
                target.x, target.y, r._calculate_camera_offset(engine.player, engine)
            )
        )
        assert (w, h) == (round(tw * 0.5), round(th * 0.5))


class TestConeCoversTheEnemyTile:
    def test_enemy_own_tile_is_in_its_cone(self, engine):
        """Cones are under the sprites now, so the enemy's own tile is filled too
        (skipping it left a dark square behind every enemy)."""
        r, *_ = _renderer()
        enemy = engine.enemies[0]
        game = Mock()
        game.game_map = engine.game_map
        game.visible_tiles = {
            (enemy.x + dx, enemy.y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)
        }
        assert (enemy.x, enemy.y) in r._enemy_vision_tiles(enemy, game)


def _tile_rect(r, engine, x, y):
    camera = r._calculate_camera_offset(engine.player, engine)
    return r._get_tile_rect(*r._world_to_console(x, y, camera))


class TestConeEdges:
    @staticmethod
    def _draw(cones, floor):
        """Draw merged cones on 10 px tiles; returns [(rect, RGBA colour)]."""
        r, ctx, *_ = _renderer()
        ren = ctx.sdl_renderer
        fills = []
        ren.fill_rect = lambda rect: fills.append((tuple(rect), ren.draw_color))
        r._draw_vision_cones(
            cones, lambda t: (t[0] * 100, t[1] * 100, 100, 100), lambda t: t in floor
        )
        return fills

    def test_more_urgent_cones_are_stronger(self):
        with open("graphics_tiles.json", encoding="utf-8") as f:
            cfg = json.load(f)["overlays"]["vision_cones"]
        for key in ("fill", "edge", "edge_width"):
            assert cfg["unaware"][key] < cfg["alert"][key] < cfg["hostile"][key]

    def test_edge_where_the_cone_meets_safe_floor_not_at_walls_or_fog(self):
        red = (220, 20, 60)
        fills = self._draw({(1, 1): (2, red)}, floor={(1, 1), (2, 1)})
        strips = [rect for rect, _ in fills if 100 not in rect[2:] or rect[2] != rect[3]]
        assert len(strips) == 1
        x, y, w, h = strips[0]
        assert x + w == 200 and (y, h) == (100, 100) and w < 100

    def test_urgent_cone_owns_the_border_with_a_weaker_one(self):
        red, yellow = (220, 20, 60), (255, 255, 0)
        floor = {(1, 1), (2, 1)}
        fills = self._draw({(1, 1): (2, red), (2, 1): (0, yellow)}, floor)
        strips = [(rect, color) for rect, color in fills if rect[2] != rect[3]]
        assert [color[:3] for _, color in strips] == [red]


class TestStateMarkers:
    def _marker_draws(self, engine, state, disabled=0):
        r, ctx, *_ = _renderer()
        markers = {}
        r.tile_manager.get_state_marker = lambda kind: markers.setdefault(kind, Mock(name=kind))
        enemy = engine.enemies[0]
        enemy.state, enemy.disabled_turns = state, disabled
        r.render_sprites_layer(engine)
        drawn = {
            kind: [c for c in ctx.sdl_renderer.copy.call_args_list if c.args[0] is tex]
            for kind, tex in markers.items()
        }
        return drawn, _tile_rect(r, engine, enemy.x, enemy.y), ctx, r

    def test_unaware_enemy_has_no_marker(self, engine):
        drawn, *_ = self._marker_draws(engine, EnemyState.UNAWARE)
        assert drawn == {}

    @pytest.mark.parametrize(
        "state,disabled,kind",
        [
            (EnemyState.ALERT, 0, "alert"),
            (EnemyState.HOSTILE, 0, "hostile"),
            (EnemyState.HOSTILE, 3, "disabled"),
        ],
    )
    def test_marker_shows_the_state_inside_the_enemy_tile(self, engine, state, disabled, kind):
        drawn, (tx, ty, tw, th), ctx, _ = self._marker_draws(engine, state, disabled)
        assert list(drawn) == [kind] and len(drawn[kind]) == 1
        x, y, w, h = drawn[kind][0].kwargs["dest"]
        assert tx <= x and ty <= y and x + w <= tx + tw and y + h <= ty + th

    def test_markers_are_drawn_after_every_sprite(self, engine):
        drawn, _, ctx, _ = self._marker_draws(engine, EnemyState.HOSTILE)
        assert ctx.sdl_renderer.copy.call_args_list[-1] is drawn["hostile"][0]


class TestTargetingUnderSprites:
    @staticmethod
    def _target(engine):
        engine.targeting_mode = True
        engine.targeting_exploit = "logic_bomb"  # AREA
        engine.cursor_position = Position(engine.player.x, engine.player.y)

    def test_fills_come_before_any_sprite(self, engine):
        self._target(engine)
        r, ctx, sprites, glows = _renderer()
        copies_at_fill = []
        r._draw_zone = Mock(
            side_effect=lambda *a, **k: copies_at_fill.append(
                len(ctx.sdl_renderer.copy.call_args_list)
            )
        )
        r.render_sprites_layer(engine)
        textures = [c.args[0] for c in ctx.sdl_renderer.copy.call_args_list]
        first = min(
            textures.index(t) for t in [sprites["player"], *glows.values()] if t in textures
        )
        assert len(copies_at_fill) == 2, "range, then area"
        assert max(copies_at_fill) <= first

    def test_overlay_layer_only_draws_the_cursor(self, engine):
        """Aimed at your own tile, the blast would hit you: the cursor is red."""
        self._target(engine)
        r, ctx, sprites, _ = _renderer()
        tints = []

        class Tex:
            def __setattr__(self, name, value):
                tints.append(value)

        sprites["targeting"] = Tex()
        r._render_movement_prediction = Mock()
        r.render_overlay_layer(engine)
        ctx.sdl_renderer.fill_rect.assert_not_called()
        assert tints[0] == Colors.RED

    def test_fills_are_light_enough_to_see_the_floor(self):
        with open("graphics_tiles.json", encoding="utf-8") as f:
            cfg = json.load(f)["overlays"]["targeting"]
        for zone in ("range", "area"):
            assert cfg[zone]["fill"] <= 0.3 < cfg[zone]["edge"]
