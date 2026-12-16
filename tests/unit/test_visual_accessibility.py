"""
Graphics-mode readability and accessibility: steady halos on moving sprites,
neutral pickup halos, code hack pips, health bars, reduced motion, high-contrast
cones, help page layout and text contrast.
"""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from rsp.core.config import GameConfig, GameSettings
from rsp.entities.base import Colors, Position
from rsp.rendering.graphics import GraphicsMapRenderer

with open("graphics_tiles.json", encoding="utf-8") as _f:
    CONFIG = json.load(_f)


class Tex:
    """A texture stand-in that keeps every tint and alpha it was given."""

    def __init__(self):
        self.tints, self.alphas = [], []

    def __setattr__(self, name, value):
        if name == "color_mod":
            self.tints.append(value)
        if name == "alpha_mod":
            self.alphas.append(value)
        object.__setattr__(self, name, value)


@pytest.fixture
def engine():
    from rsp.core.engine import GameEngine

    settings = GameSettings()
    settings.graphics_mode = "graphics"
    game = GameEngine(sound_manager=Mock(), settings=settings)
    if game.dialogue_state.is_active():
        game.dialogue_state.close()
    game.enemy_manager.enemies.clear()
    m = game.game_map
    for group in (m.cooling_nodes, m.cpu_recovery_nodes, m.ghost_nodes, m.code_hacks):
        group.clear()
    for group in (m.exploit_pickups, m.permanent_upgrades, m.story_fragments):
        group.clear()
    m.gateway = None
    return game


def _free_neighbour(game):
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        p = Position(game.player.x + dx, game.player.y + dy)
        if game.game_map.is_valid_position(p) and not game.game_map.is_wall(p):
            return p
    raise AssertionError("test map needs a free tile next to the player")


def _renderer(**settings_values):
    settings = GameSettings()
    settings.graphics_mode = "graphics"
    settings.reduced_motion = settings.high_contrast_cones = False
    for key, value in settings_values.items():
        setattr(settings, key, value)
    tm = Mock()
    tm.tile_width = tm.tile_height = 64
    tm.glow_margin = Mock(return_value=8)
    tm.tile_mappings = {"glow": CONFIG["glow"], "overlays": CONFIG["overlays"]}
    tm.mood = lambda name: CONFIG["moods"][name]
    sprites, glows, pips = {}, {}, {}
    tm.get_tile = lambda name, fail_silently=False: sprites.setdefault(name, Tex())
    tm.get_glow = lambda name, white=False: glows.setdefault((name, white), Tex())
    tm.get_code_pips = lambda color: pips.setdefault(color, Tex())
    tm.get_animated_tile = Mock(side_effect=lambda name, t, x, y: tm.get_tile(name))
    tm.is_tintable = lambda name: name in ("codehack", "exploit")
    ctx = Mock()
    ctx.sdl_window.size = ctx.sdl_renderer.output_size = (1920, 1080)
    r = GraphicsMapRenderer(tile_manager=tm, context=ctx, settings=settings)
    return SimpleNamespace(r=r, ctx=ctx, tm=tm, sprites=sprites, glows=glows, pips=pips)


class TestSteadyHalos:
    def test_halo_and_frames_do_not_jump_when_the_player_steps(self, engine, monkeypatch):
        monkeypatch.setattr("rsp.rendering.graphics.time.time", lambda: 100.3)
        alphas, keys = [], []
        for _ in range(2):
            k = _renderer()
            k.r.render_sprites_layer(engine)
            alphas.append(k.glows[("player", False)].alphas[0])
            keys.append([c.args[2:] for c in k.tm.get_animated_tile.call_args_list])
            engine.player.position = _free_neighbour(engine)
            engine.visibility_manager.invalidate_cache()
        assert alphas[0] == alphas[1] and keys[0] == keys[1]

    def test_enemy_halo_phase_is_its_own(self, engine, monkeypatch):
        monkeypatch.setattr("rsp.rendering.graphics.time.time", lambda: 100.3)
        enemy = engine.enemy_manager.spawn_enemy(_free_neighbour(engine), "hunter")
        engine.player.can_see_enemy = Mock(return_value=True)
        alphas = []
        for dx in (0, 1):
            enemy.position = Position(enemy.x + dx, enemy.y)
            k = _renderer()
            k.r.render_sprites_layer(engine)
            alphas.append(k.glows[("Hunter", False)].alphas[0])
        assert alphas[0] == alphas[1]


class TestPickups:
    def test_pickup_halo_is_neutral_not_an_enemy_colour(self, engine):
        p = _free_neighbour(engine)
        engine.game_map.code_hacks[(p.x, p.y)] = SimpleNamespace(color_name="crimson")
        k = _renderer()
        k.r.render_sprites_layer(engine)
        tint = tuple(CONFIG["glow"]["pickup_tint"])
        assert tint in k.glows[("codehack", True)].tints
        assert max(tint) - min(tint) <= 60 and min(tint) >= 150
        assert Colors.CRIMSON in k.sprites["codehack"].tints, "the sprite keeps its colour"

    def test_code_hack_carries_its_pips(self, engine):
        p = _free_neighbour(engine)
        engine.game_map.code_hacks[(p.x, p.y)] = SimpleNamespace(color_name="emerald")
        k = _renderer()
        k.r.render_sprites_layer(engine)
        assert list(k.pips) == ["emerald"]

    def test_every_code_colour_has_its_own_number_of_pips(self):
        from rsp.rendering.state_markers import CODE_HACK_COLORS, pip_pixels

        assert set(CODE_HACK_COLORS) == {
            "crimson",
            "azure",
            "emerald",
            "golden",
            "violet",
            "silver",
        }
        counts = [
            int(np.all(pip_pixels(c, 1)[..., :3] == 255, axis=-1).sum()) for c in CODE_HACK_COLORS
        ]
        assert counts == [1, 2, 3, 4, 5, 6]


class TestHealthBar:
    def _bar(self, engine, share):
        enemy = engine.enemy_manager.spawn_enemy(_free_neighbour(engine), "hunter")
        enemy.cpu = enemy.max_cpu * share
        engine.player.can_see_enemy = Mock(return_value=True)
        k = _renderer()
        k.r._draw_health_bar = Mock()
        k.r.render_sprites_layer(engine)
        return k.r._draw_health_bar

    def test_only_damaged_enemies_show_one(self, engine):
        self._bar(engine, 1).assert_not_called()

    def test_damaged_enemy_shows_its_share(self, engine):
        bar = self._bar(engine, 0.5)
        bar.assert_called_once()
        assert bar.call_args.args[-1] == pytest.approx(0.5)

    def test_damage_never_recolours_the_sprite(self, engine):
        """A red tint turned damaged yellow enemies orange, the mobile colour."""
        enemy = engine.enemy_manager.spawn_enemy(_free_neighbour(engine), "firewall")
        enemy.cpu = enemy.max_cpu * 0.25
        engine.player.can_see_enemy = Mock(return_value=True)
        k = _renderer()
        k.r.render_sprites_layer(engine)
        assert k.sprites["Firewall"].tints == []

    def test_bar_is_inside_the_tile_and_never_empty(self):
        from rsp.rendering.overlay_rules import health_bar_rects

        back, fill = health_bar_rects((100, 100, 64, 64), 0.5, 0.08)
        assert back[0] >= 100 and back[1] + back[3] <= 164 and back[0] + back[2] <= 164
        assert fill[2] == pytest.approx((back[2] - 2) / 2, abs=1)
        assert health_bar_rects((0, 0, 64, 64), 0.001, 0.08)[1][2] >= 1


class TestReducedMotion:
    def test_off_by_default_and_saved(self):
        assert GameSettings.DEFAULTS["reduced_motion"] is False
        assert GameSettings.DEFAULTS["high_contrast_cones"] is False

    def test_nothing_changes_with_time(self, engine, monkeypatch):
        engine.player.trace_level = 100
        seen = []
        for now in (100.0, 100.7, 103.1):
            monkeypatch.setattr("rsp.rendering.graphics.time.time", lambda now=now: now)
            k = _renderer(reduced_motion=True)
            colors = []
            monkeypatch.setattr(
                k.r,
                "_draw_outline_box",
                lambda ren, rect, c, thickness=1, out=colors: out.append(c),
            )
            k.r.render_sprites_layer(engine)
            k.r._render_trace_vignette(engine)
            k.tm.get_animated_tile.assert_not_called()
            glow = [g.alphas for g in k.glows.values()]
            seen.append((glow, colors, k.r._get_rainbow_color(), k.r._get_pulse_intensity()))
        assert seen[0] == seen[1] == seen[2]
        assert seen[0][1], "the trace frame still shows"

    def test_no_explosion_particles(self, engine):
        engine.particle_system, engine.tile_manager = Mock(), Mock()
        engine.settings.show_particle_effects = True
        engine.settings.reduced_motion = True
        engine.trigger_death_particles("Hunter", 1, 1)
        engine.particle_system.create_death_explosion.assert_not_called()


class TestHighContrastCones:
    def test_stronger_than_the_normal_cones_in_every_state(self):
        normal = CONFIG["overlays"]["vision_cones"]
        strong = CONFIG["overlays"]["vision_cones_high_contrast"]
        for state in ("unaware", "alert", "hostile"):
            for key in ("fill", "edge", "edge_width"):
                assert strong[state][key] > normal[state][key]

    def test_setting_picks_the_strong_cones(self):
        alphas = []
        for on in (False, True):
            k = _renderer(high_contrast_cones=on)
            ren = k.ctx.sdl_renderer
            drawn = []
            ren.fill_rect = lambda rect, out=drawn, ren=ren: out.append(ren.draw_color[3])
            k.r._draw_vision_cones({(0, 0): (2, (220, 20, 60))}, lambda t: (0, 0, 64, 64), bool)
            alphas.append(drawn[0])
        assert alphas[1] > alphas[0]


class TestSettingsMenu:
    def _menu(self):
        from rsp.ui.menu_settings import SettingsMenu

        settings = GameSettings()
        settings.graphics_mode = "graphics"
        return SettingsMenu(settings)

    def test_both_options_are_offered(self):
        keys = {o.get("key") for o in self._menu().options}
        assert {"reduced_motion", "high_contrast_cones"} <= keys

    def test_options_do_not_run_into_the_restart_note(self):
        menu = self._menu()
        box_top, spacing = 2, 3  # as render() and handle_mouse_motion()
        back_row = box_top + 5 + (len(menu.options) - 1) * spacing
        note_row = box_top + (GameConfig.SCREEN_HEIGHT - 4) - 1 - menu.RESTART_NOTE_ROWS_UP
        assert back_row < note_row


class TestHelpPages:
    def _menu(self, window=(1920, 1080), tile=64):
        from rsp.ui.menu_help_graphics import GraphicalHelpMenu

        ctx, tm = Mock(), Mock()
        ctx.sdl_window.size = window
        tm.tile_width = tm.tile_height = tile
        menu = GraphicalHelpMenu(ctx, tm)
        menu._build_pages()
        return menu, ctx

    @pytest.mark.parametrize("window,tile", [((1920, 1080), 64), ((1280, 800), 48)])
    def test_item_and_enemy_sprites_stay_clear_of_the_text(self, window, tile):
        menu, ctx = self._menu(window, tile)
        menu.current_page = 1
        menu.render_sprites()
        char = window[0] / GameConfig.SCREEN_WIDTH
        columns = sorted({line[0] * char for line in menu.pages[1]["text_lines"]})
        for call in ctx.sdl_renderer.copy.call_args_list:
            x, _, w, _ = call.kwargs["dest"]
            text_x = min(c for c in columns if c > x)
            assert x >= 0 and x + w <= text_x

    def test_map_page_explains_the_visual_cues(self):
        menu, _ = self._menu()
        page = next(p for p in menu.pages if "READING THE MAP" in p["title"])
        text = " ".join(line[2] for line in page["text_lines"]).lower()
        for cue in ("cone", "arrow", "halo", "hostile", "trace", "bar", "dots", "remembered"):
            assert cue in text, cue

    def test_map_page_fits_the_screen(self):
        menu, _ = self._menu()
        page = next(p for p in menu.pages if "READING THE MAP" in p["title"])
        for x, y, text, _ in page["text_lines"]:
            assert x + len(text) <= GameConfig.SCREEN_WIDTH - 1
            assert y < GameConfig.SCREEN_HEIGHT - 3


class TestTextContrast:
    @staticmethod
    def _ratio(a, b):
        def lum(c):
            v = [x / 255 for x in c]
            v = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
            return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]

        hi, lo = sorted((lum(a), lum(b)), reverse=True)
        return (hi + 0.05) / (lo + 0.05)

    @pytest.mark.parametrize(
        "fg,bg",
        [
            ("RED", "UI_BG"),
            ("CRITICAL", "UI_BG"),
            ("SYSTEM", "UI_BG"),
            ("ELECTRIC_PURPLE", "UI_BG"),
            ("GREEN", "UI_ACCENT"),
            ("RED", "UI_ACCENT"),
            ("HINT", "POPUP"),
        ],
    )
    def test_small_text_meets_4_5(self, fg, bg):
        assert self._ratio(Colors.get_color(fg), Colors.get_color(bg)) >= 4.5


def test_no_black_strip_above_the_map(engine):
    k = _renderer()
    ren = k.ctx.sdl_renderer
    fills = []
    ren.fill_rect = lambda rect: fills.append((tuple(rect), tuple(ren.draw_color[:3])))
    k.r.render_sprites_layer(engine)
    right = 1920 * GameConfig.GAME_AREA_WIDTH() // GameConfig.SCREEN_WIDTH
    assert ((0, 0, right, 64), tuple(Colors.UI_BG)) in fills


class TestArrows:
    def test_every_step_shows_on_its_own_cone(self):
        """A hostile enemy's third arrow used to vanish into its red cone."""
        from rsp.rendering.overlay_rules import arrow_color
        from rsp.utils.colors import ColorManager

        cfg = CONFIG["overlays"]["arrows"]
        floor = (7, 8, 42)
        for state in ("unaware", "alert", "hostile"):
            color = ColorManager.get_enemy_state_color(state)
            fill = CONFIG["overlays"]["vision_cones"][state]["fill"]
            cone = tuple(c * fill + f * (1 - fill) for c, f in zip(color, floor, strict=True))
            for step in range(3):
                assert TestTextContrast._ratio(arrow_color(color, step, cfg), cone) >= 2

    def test_later_steps_are_smaller_and_dimmer(self):
        cfg = CONFIG["overlays"]["arrows"]
        for key in ("scale", "fade"):
            assert cfg[key] == sorted(cfg[key], reverse=True) and len(set(cfg[key])) == 3

    def test_damage_does_not_change_the_arrow_colour(self, engine):
        enemy = engine.enemy_manager.spawn_enemy(_free_neighbour(engine), "patrol")
        engine.player.can_see_enemy = Mock(return_value=True)
        target = Position(enemy.x, enemy.y + 1)
        if target == engine.player.position:
            target = Position(enemy.x, enemy.y - 1)
        engine.get_enemy_next_positions = Mock(return_value=[target])
        tints = []
        for share in (1, 0.25):
            enemy.cpu = enemy.max_cpu * share
            k = _renderer()
            k.r._render_movement_prediction(
                engine, k.r._calculate_camera_offset(engine.player, engine), 8
            )
            tints.append(k.sprites["arrow"].tints)
        assert tints[0] and tints[0] == tints[1]


class TestAchievementPopups:
    @staticmethod
    def _render(dialogue, active, enabled=True):
        from rsp.rendering.core import GameRenderer

        game = Mock()
        game.pending_death_dialogue = False
        game.dialogue_state.is_active.return_value = dialogue
        game.dialogue_state.get_active.return_value = None
        game.settings.show_achievement_popups = enabled
        game.achievement_popup_manager.has_active_popup.return_value = active
        renderer = GameRenderer.__new__(GameRenderer)
        renderer._render_dialogue_and_popups(Mock(), game)
        return game.achievement_popup_manager

    def test_new_popup_waits_for_the_dialogue_to_close(self):
        self._render(dialogue=True, active=False).update.assert_not_called()
        self._render(dialogue=False, active=False).update.assert_called_once()

    def test_open_popup_still_shows_and_times_out(self):
        self._render(dialogue=True, active=True).render.assert_called_once()

    def test_setting_turns_popups_off_during_play(self):
        self._render(dialogue=False, active=False, enabled=False).render.assert_not_called()
