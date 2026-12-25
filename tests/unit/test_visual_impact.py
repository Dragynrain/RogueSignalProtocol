"""
Visual impact and readability: tile scaling on large displays, explosions that
land where the enemy died, hit numbers, HUD meters, a log that can be scanned,
mode hints and dialogue sizing.
"""

import json
import time
import warnings
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest
import tcod

from rsp.core.config import GameConfig, GameSettings
from rsp.entities.base import Colors, EnemyState, Position
from rsp.rendering.dimensions import TileDimensionCalculator
from rsp.rendering.particles import Particle, ParticleSystem


def _console():
    return tcod.console.Console(GameConfig.SCREEN_WIDTH, GameConfig.SCREEN_HEIGHT)


def _row(console, y, x0=0, x1=None):
    return "".join(chr(c) for c in console.ch[y, x0:x1])


def _text(console):
    return "\n".join(_row(console, y) for y in range(console.height))


@pytest.fixture
def engine():
    from rsp.core.engine import GameEngine

    settings = GameSettings()
    settings.graphics_mode = "graphics"
    game = GameEngine(sound_manager=Mock(), settings=settings)
    if game.dialogue_state.is_active():
        game.dialogue_state.close()
    game.enemy_manager.enemies.clear()
    game.message_log.messages.clear()
    return game


class TestTileScale:
    @pytest.mark.parametrize(
        "window,tile",
        [
            ((1280, 800), 64),
            ((1920, 1080), 64),
            ((2560, 1440), 64),
            ((3440, 1440), 64),
            ((3840, 2160), 128),
            ((3840, 2050), 128),  # maximized on 4K, less the title bar and taskbar
            ((5760, 3240), 192),
        ],
    )
    def test_tiles_grow_in_whole_steps_with_the_window(self, window, tile):
        """64 px tiles on a 4K display were half the intended size."""
        calc = TileDimensionCalculator.calculate_from_window
        assert calc(window, "graphics", "normal") == (tile, tile)

    def test_compact_tiles_scale_and_keep_their_own_art(self):
        from rsp.rendering.tiles import TileManager

        assert TileDimensionCalculator.calculate_from_window(
            (3840, 2160), "graphics", "compact"
        ) == (96, 96)
        tm = TileManager.__new__(TileManager)
        for width, scale, compact in (
            (48, "compact", True),
            (96, "compact", True),
            (64, "normal", False),
            (128, "normal", False),
        ):
            tm.tile_width, tm.ui_scale = width, scale
            assert tm._is_compact_size() is compact

    def test_status_bar_never_covers_the_first_map_row(self):
        for w, h in ((1920, 1080), (2560, 1440), (3840, 2160), (3840, 2050)):
            _, tile = TileDimensionCalculator.calculate_from_window((w, h), "graphics", "normal")
            assert tile * GameConfig.STATUS_BAR_HEIGHT() >= 2 * h / GameConfig.SCREEN_HEIGHT


class _Recorder:
    """A stand-in SDL renderer that keeps every filled rect."""

    def __init__(self):
        self.draw_color, self.draw_blend_mode, self.rects = None, None, []

    def fill_rect(self, rect):
        self.rects.append(tuple(rect))


def _render_particles(ps, tile=64, origin_y=64):
    renderer = _Recorder()
    ps.render(renderer, 0, 0, tile, tile, 50, 50, 5000, 5000, origin_y=origin_y)
    return renderer.rects


class TestExplosion:
    def test_particles_start_at_the_centre_of_the_tile(self):
        """They started at the top left corner, one row above the enemy."""
        ps = ParticleSystem()
        ps.particles = [Particle(3.0, 2.0, 0, 0, (255, 0, 0), 10, time.time(), 5.0)]
        ((x, y, w, h),) = _render_particles(ps)
        assert (x + w / 2, y + h / 2) == (3.5 * 64, 64 + 2.5 * 64)

    def test_particles_scale_with_the_tiles(self):
        ps = ParticleSystem()
        ps.particles = [Particle(3.0, 2.0, 0, 0, (255, 0, 0), 10, time.time(), 5.0)]
        assert _render_particles(ps, tile=128, origin_y=128)[0][2] == 20

    def test_burst_stays_near_the_enemy(self):
        """At 70 tiles a second the pieces crossed the map before they were seen."""
        ps = ParticleSystem()
        ps.create_death_explosion(20, 20, [(255, 0, 0)], particle_count=200)
        for p in ps.particles:
            p.lifetime = 10
        for _ in range(15):
            ps.update(1 / 30)
        reach = [max(abs(p.x - 20), abs(p.y - 20)) for p in ps.particles]
        assert 1 < max(reach) < 7

    def test_shockwave_opens_at_the_enemy_and_ends(self):
        ps = ParticleSystem()
        ps.create_death_explosion(5, 5, [(255, 0, 0)], particle_count=0)
        (wave,) = ps.shockwaves
        assert (wave.x, wave.y) == (5, 5)
        assert _render_particles(ps)
        wave.birth_time -= 10
        assert not _render_particles(ps)
        ps.update(0.01)
        assert ps.shockwaves == []

    def test_clear_removes_shockwaves(self):
        ps = ParticleSystem()
        ps.create_death_explosion(5, 5, [(255, 0, 0)])
        ps.clear()
        assert ps.shockwaves == []

    def test_bright_sprite_colours_are_not_dropped(self):
        """uint8 sums wrapped round, so the brightest pixels counted as dark."""
        from rsp.rendering.tiles import TileManager

        settings = GameSettings()
        settings.graphics_mode = "graphics"
        ctx = Mock()
        ctx.sdl_window.size = (1920, 1080)
        tm = TileManager(ctx, settings)
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            np.random.seed(1)
            for name in ("Firewall", "Scanner", "Bot", "Hunter"):
                colors = tm.extract_sprite_colors(name, 10)
                # No pieces in the sprite's dark outline colour
                assert colors and all(sum(c) >= 200 for c in colors), name

    def test_particles_go_under_an_open_dialogue(self):
        """They used to be drawn over the dialogue's text."""
        from rsp.rendering.core import GameRenderer

        for active in (True, False):
            order = []
            r = GameRenderer.__new__(GameRenderer)
            r._is_graphics_mode_available = lambda: True
            r.context, r.graphics_renderer, r.ui_renderer = Mock(), Mock(), Mock()
            r._render_dialogue_and_popups = lambda *a: None
            r.graphics_renderer.render_particles_layer = lambda g, o=order: o.append("particles")
            r.context.sdl_renderer.copy = lambda t, o=order: o.append("console")
            game = Mock()
            game.dialogue_state.is_active.return_value = active
            r._render_main_game_screen(_console(), game)
            assert order == (["particles", "console"] if active else ["console", "particles"])


class TestHitFeedback:
    """Numbers come from each CPU change as it happens (Player and Enemy record
    them), not from comparing CPU between frames."""

    @staticmethod
    def _game(cpu=100, enemy_cpu=40, level=1, sees=True):
        from rsp.entities.characters import Enemy
        from rsp.entities.player import Player

        player = Player(1, 2)
        player.cpu = cpu
        player.can_see_enemy = lambda e, m: sees
        enemy = Enemy(Position(4, 5), "hunter")
        enemy.cpu = enemy_cpu
        return SimpleNamespace(player=player, enemies=[enemy], level=level, game_map=None)

    def _feedback(self, game, now):
        from rsp.rendering.hit_feedback import HitFeedback

        fb = HitFeedback()
        fb.observe(game, now)
        return fb

    def test_nothing_before_a_change(self):
        now = time.time()
        game = self._game()
        fb = self._feedback(game, now)
        fb.observe(game, now + 0.1)
        assert fb.active(now + 0.1) == [] and fb.player_flash(now + 0.1) == 0

    def test_damage_to_the_player_is_a_red_number_and_a_flash(self):
        now = time.time()
        game = self._game()
        fb = self._feedback(game, now)
        game.player.take_damage(15)
        fb.observe(game, now)
        (hit,) = fb.active(now)
        assert (hit.text, hit.color, hit.x, hit.y) == ("-15", Colors.RED, 1, 2)
        assert fb.player_flash(now) == 1
        assert 0 < fb.player_flash(now + 0.2) < 1
        assert fb.player_flash(now + 5) == 0 and fb.active(now + 5) == []

    def test_healing_is_green_and_does_not_flash(self):
        now = time.time()
        game = self._game(cpu=50)
        fb = self._feedback(game, now)
        game.player.cpu += 20
        fb.observe(game, now)
        (hit,) = fb.active(now)
        assert (hit.text, hit.color) == ("+20", Colors.GREEN)
        assert fb.player_flash(now) == 0

    def test_damage_and_healing_in_one_frame_both_show(self):
        """Taking 10 and restoring 10 before the next frame showed nothing."""
        now = time.time()
        game = self._game(cpu=50)
        fb = self._feedback(game, now)
        game.player.take_damage(10)
        game.player.cpu += 10
        fb.observe(game, now)
        assert sorted(h.text for h in fb.active(now)) == ["+10", "-10"]
        assert fb.player_flash(now) == 1

    def test_damage_to_an_enemy_shows_only_when_it_is_seen(self):
        for sees in (True, False):
            now = time.time()
            game = self._game(sees=sees)
            fb = self._feedback(game, now)
            game.enemies[0].cpu = 15
            fb.observe(game, now)
            assert [h.text for h in fb.active(now)] == (["-25"] if sees else [])

    def test_a_killing_blow_shows_its_number(self):
        """The enemy was gone from the list before the next frame compared it."""
        now = time.time()
        game = self._game(enemy_cpu=20)
        fb = self._feedback(game, now)
        enemy = game.enemies[0]
        enemy.take_damage(30)
        game.enemies.remove(enemy)
        fb.observe(game, now)
        (hit,) = fb.active(now)
        assert (hit.x, hit.y) == (4, 5) and hit.text.startswith("-")

    def test_a_number_shows_where_the_change_happened(self):
        now = time.time()
        game = self._game()
        fb = self._feedback(game, now)
        game.player.take_damage(5)
        game.player.position = Position(9, 9)
        fb.observe(game, now)
        (hit,) = fb.active(now)
        assert (hit.x, hit.y) == (1, 2)

    def test_changes_made_away_from_the_map_are_not_shown_later(self):
        from rsp.rendering.hit_feedback import NUMBER_SECONDS

        now = time.time()
        game = self._game()
        fb = self._feedback(game, now)
        game.player.take_damage(5)
        later = now + NUMBER_SECONDS + 1
        fb.observe(game, later)
        assert fb.active(later) == [] and fb.player_flash(later) == 0

    def test_a_new_level_is_not_a_hit(self):
        now = time.time()
        game = self._game(cpu=50)
        fb = self._feedback(game, now)
        game.level, game.player.cpu = 2, 100
        fb.observe(game, now)
        assert fb.active(now) == []

    def test_numbers_have_a_shape_for_every_character(self):
        from rsp.rendering.hit_feedback import number_cells

        for text in ("-0123456789", "+5"):
            cells, width = number_cells(text)
            assert cells and width == 4 * len(text) - 1
            assert all(0 <= x < width and 0 <= y < 5 for x, y in cells)


class TestHudMeters:
    def test_a_meter_fills_by_share(self):
        from rsp.ui.status_bar import meter_cells

        assert [meter_cells(s, 10) for s in (-1, 0, 0.01, 0.5, 1, 1.4)] == [0, 0, 1, 5, 10, 10]

    def test_stats_show_their_level_as_a_bar(self, engine):
        from rsp.ui.status_bar import METER_TRACK, StatusBarRenderer, meter_color

        engine.player.cpu = engine.player.max_cpu // 2
        engine.player.heat = 0
        console = _console()
        StatusBarRenderer(engine.settings).render_top_status_bar(console, engine)
        row = _row(console, 0)
        start, end = row.index("CPU"), row.index("Heat")
        cells = [tuple(c) for c in console.bg[0, start : start + 11]]
        lit = [c == meter_color(Colors.YELLOW) for c in cells]
        assert sum(lit) in (5, 6) and lit[0] and not lit[-1]
        assert cells[-1] == METER_TRACK != tuple(Colors.UI_BG)  # the empty part shows too
        assert tuple(console.bg[0, end]) == METER_TRACK

    def test_text_stays_readable_on_the_bar(self):
        from rsp.ui.status_bar import meter_color

        def lum(c):
            v = [x / 255 for x in c]
            v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
            return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]

        for color in (Colors.GREEN, Colors.YELLOW, Colors.RED):
            back = meter_color(color)
            assert (lum(color) + 0.05) / (lum(back) + 0.05) >= 4.5
            assert (lum(back) + 0.05) / (lum(Colors.UI_BG) + 0.05) >= 1.2


class TestMessageLog:
    @staticmethod
    def _wrap(*messages):
        from rsp.ui.message_log import MessageLogRenderer

        return MessageLogRenderer()._wrap_messages([(m, Colors.WHITE) for m in messages])

    def test_repeats_collapse_into_one_line_with_a_count(self):
        lines = [t for t, _ in self._wrap("Scanner hit", "Scanner hit", "Scanner hit", "Bot hit")]
        assert lines == ["Scanner hit (x3)", "Bot hit"]

    def test_same_text_later_is_a_new_message(self):
        assert len(self._wrap("A", "B", "A")) == 3

    def test_wrapped_lines_are_indented(self):
        """A wall of same-coloured lines hid where one message ended."""
        lines = [t for t, _ in self._wrap("one two three four five six seven eight nine ten")]
        assert len(lines) > 1 and not lines[0].startswith(" ")
        assert all(t.startswith(" ") and not t.startswith("  ") for t in lines[1:])
        assert all(len(t) <= GameConfig.LOG_WIDTH - 2 for t in lines)

    def test_log_stays_up_in_look_mode(self, engine):
        from rsp.ui.message_log import MessageLogRenderer

        engine.message_log.add_message("Still here")
        engine.look_mode = True
        console = _console()
        MessageLogRenderer(engine.settings).render_system_log(console, engine)
        assert "Still here" in _text(console)


class TestInfoPanel:
    @staticmethod
    def _lines(engine):
        from rsp.ui.info_panel import InfoProvider

        return {
            line["text"]: line["color"] for line in InfoProvider.get_default_info(engine)["lines"]
        }

    def _spawn(self, engine, *states):
        for i, state in enumerate(states):
            e = engine.enemy_manager.spawn_enemy(Position(engine.player.x, engine.player.y), "bot")
            e.state = state

    def test_undetected(self, engine):
        self._spawn(engine, EnemyState.UNAWARE)
        assert self._lines(engine)["Undetected"] == Colors.GREEN

    def test_searching(self, engine):
        self._spawn(engine, EnemyState.UNAWARE, EnemyState.ALERT)
        assert self._lines(engine)["? Searching: 1"] == Colors.ENEMY_ALERT

    def test_hunted_wins_over_searching(self, engine):
        self._spawn(engine, EnemyState.HOSTILE, EnemyState.HOSTILE, EnemyState.ALERT)
        lines = self._lines(engine)
        assert lines["! Hunting you: 2"] == Colors.RED
        assert not any("Searching" in t for t in lines)

    def test_enemy_facts_are_one_per_line_with_the_state_in_its_colour(self, engine):
        from rsp.ui.info_panel import InfoProvider
        from rsp.utils.inspection import EntityInspector

        self._spawn(engine, EnemyState.HOSTILE)
        enemy = engine.enemies[0]
        info = InfoProvider._format_entity_info(
            engine, EntityInspector._inspect_enemy(enemy, engine)
        )
        lines = {line["text"]: line["color"] for line in info["lines"]}
        assert lines["State: Hostile"] == Colors.RED  # the brighter red meant for text
        assert f"CPU: {enemy.cpu}/{enemy.max_cpu}" in lines
        assert not any("|" in t for t in lines)


class TestModeHints:
    @staticmethod
    def _bottom(engine):
        from rsp.ui.status_bar import StatusBarRenderer

        console = _console()
        StatusBarRenderer(engine.settings).render_bottom_panel(console, engine)
        return _row(console, GameConfig.SCREEN_HEIGHT - 1)

    def test_no_hint_in_normal_play(self, engine):
        assert self._bottom(engine).strip() == "[Inv]"

    def test_targeting_names_the_exploit_and_the_keys(self, engine):
        engine.targeting_mode, engine.targeting_exploit = True, "denial_of_service"
        row = self._bottom(engine)
        assert "TARGETING Denial of Service" in row and "Fire: " in row and "Cancel: " in row
        assert row.rstrip().endswith("[Inv]")

    def test_look_mode_says_how_to_leave(self, engine):
        engine.look_mode = True
        row = self._bottom(engine)
        assert "LOOK MODE" in row and "Exit: " in row


def test_virus_condition_is_bright_enough_to_read(engine):
    """It was dark green on the navy panel."""
    from rsp.ui.status_bar import StatusBarRenderer

    engine.player.temporary_effects["virus_turns"] = 4
    console = _console()
    StatusBarRenderer(engine.settings).render_bottom_panel(console, engine)
    row = GameConfig.PANEL_Y() + 3
    assert tuple(console.fg[row, _row(console, row).index("Virus")]) == tuple(Colors.VIRUS)


class TestDialogue:
    @staticmethod
    def _height(dialogue):
        from rsp.ui.dialogue import UnifiedRenderer

        state = SimpleNamespace(last_render_coords=None)
        console = _console()
        UnifiedRenderer.render(console, dialogue, state)
        return state.last_render_coords["box_height"], console

    def test_box_fits_its_text(self):
        from rsp.ui.dialogue import create_gateway_dialogue, create_intro_dialogue

        short, _ = self._height(create_gateway_dialogue(1))
        long, console = self._height(create_intro_dialogue())
        assert short < long
        assert "Continue" in _text(console)

    def test_death_says_what_killed_you_and_where(self):
        from rsp.systems.death import DeathEvent
        from rsp.ui.dialogue import create_death_dialogue

        event = DeathEvent(cause="combat", source="hunter", level=2, turn=87)
        _, console = self._height(create_death_dialogue(event=event))
        text = _text(console)
        assert "Deleted by: Hunter" in text
        assert "Level 2, turn 87" in text

    @pytest.mark.parametrize(
        "cause,source,expected",
        [("virus", None, "Virus"), ("overheat", None, "Overheating"), ("combat", None, "Combat")],
    )
    def test_death_cause_without_a_source(self, cause, source, expected):
        from rsp.systems.death import DeathEvent
        from rsp.ui.dialogue import create_death_dialogue

        event = DeathEvent(cause=cause, source=source, level=1, turn=3)
        assert f"Deleted by: {expected}" in create_death_dialogue(event=event).message


class TestMenus:
    def test_base_game_modifier_text_is_not_cut(self):
        from rsp.ui.menu_ascension import AscensionMenu

        background = Mock()
        background.should_load_background.return_value = True
        background.background_texture = object()
        menu = AscensionMenu(highest_unlocked=0, background=background)
        console = _console()
        menu.render(console)
        assert "modifiers" in _text(console)

    def test_locked_levels_do_not_look_ticked(self):
        """Settings use [X] for "on", so a locked level must not."""
        from rsp.ui.menu_ascension import AscensionMenu

        console = _console()
        AscensionMenu(highest_unlocked=0).render(console)
        assert "[X]" not in _text(console) and "locked" in _text(console)

    def test_ascension_hint_names_the_keys_in_use(self):
        """It said D-pad to keyboard players whenever the menu art was shown."""
        from rsp.input.device_tracker import InputDeviceType, set_last_device
        from rsp.ui.menu_ascension import AscensionMenu

        background = Mock()
        background.should_load_background.return_value = True
        background.background_texture = object()
        set_last_device(InputDeviceType.KEYBOARD)
        console = _console()
        AscensionMenu(highest_unlocked=0, background=background).render(console)
        assert "D-pad" not in _text(console) and "Enter" in _text(console)

    def test_help_labels_sit_over_their_sprites(self):
        from rsp.ui.menu_help_graphics import GraphicalHelpMenu

        tm, ctx = Mock(), Mock()
        tm.tile_width = tm.tile_height = 64
        ctx.sdl_window.size = (1920, 1080)
        menu = GraphicalHelpMenu(ctx, tm)
        menu.render(_console())
        menu.render_sprites()
        cell = 1920 / GameConfig.SCREEN_WIDTH
        labels = {t: (x + len(t) / 2) * cell for x, _, t, _ in menu.pages[0]["text_lines"]}
        centres = [c.kwargs["dest"][0] + 32 for c in ctx.sdl_renderer.copy.call_args_list]
        names = ("Player", "Floor", "Wall", "Blind Spot", "Gateway", "Data Fragment")
        for name, centre in zip(names, centres, strict=True):
            assert abs(labels[name] - centre) <= cell, name

    def test_gamepad_page_has_one_title(self):
        from rsp.ui.menu_help_graphics import GraphicalHelpMenu

        menu = GraphicalHelpMenu(Mock(), Mock())
        menu.render(_console())
        page = menu.pages[-1]
        assert page["title"] not in [t for _, _, t, _ in page["text_lines"]]

    def test_info_panel_border_has_no_stub_in_glyph_mode(self, engine):
        """The status bar has no lower border there, so nothing joins the panel."""
        from rsp.ui.info_panel import InfoPanelRenderer

        for mode, char in (("glyph", "║"), ("graphics", "╣")):
            engine.settings.graphics_mode = mode
            console = _console()
            InfoPanelRenderer.render(console, engine)
            assert chr(console.ch[1, GameConfig.GAME_AREA_WIDTH()]) == char


def test_arrows_are_joined_into_a_path():
    """Dots between the arrows tie a path to its enemy when paths cross."""
    from rsp.rendering.overlay_rules import path_dots

    a, b = (0, 0, 64, 64), (64, 64, 64, 64)
    dots = path_dots(a, b, 0.1)
    assert dots
    for x, y, w, h in dots:
        assert w == h == 6 and abs((x + w / 2) - (y + h / 2)) <= 1
        assert 32 < x + w / 2 < 96


def test_arrow_sizes_are_large_enough_to_see():
    with open("graphics_tiles.json", encoding="utf-8") as f:
        arrows = json.load(f)["overlays"]["arrows"]
    assert arrows["scale"][0] >= 0.75 and arrows["scale"][-1] >= 0.5
