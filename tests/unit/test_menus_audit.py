"""
Menus and popups: achievement popups never cover a dialogue and can be turned
off in Settings, the achievements screen lists every category, and help
describes code patches the way they work.
"""

from unittest.mock import Mock

import tcod

from rsp.core.config import GameConfig, GameSettings


def _console():
    return tcod.console.Console(GameConfig.SCREEN_WIDTH, GameConfig.SCREEN_HEIGHT)


class TestPopupsUnderDialogues:
    def _renderer_and_game(self, dialogue_open):
        from rsp.rendering.core import GameRenderer

        calls = []
        r = GameRenderer.__new__(GameRenderer)
        game = Mock()
        game.pending_death_dialogue = False
        game.settings.show_achievement_popups = True
        game.dialogue_state.is_active.return_value = dialogue_open
        game.dialogue_state.get_active.return_value = Mock()
        manager = game.achievement_popup_manager
        manager.has_active_popup.return_value = True
        manager.update.side_effect = lambda: calls.append("update")
        manager.render.side_effect = lambda c: calls.append("popup")
        return r, game, calls

    def test_an_open_dialogue_is_drawn_over_an_active_popup(self, monkeypatch):
        from rsp.rendering import core

        r, game, calls = self._renderer_and_game(dialogue_open=True)
        monkeypatch.setattr(
            core.UnifiedRenderer, "render", lambda *a, **k: calls.append("dialogue")
        )
        r._render_dialogue_and_popups(_console(), game)
        assert calls.index("popup") < calls.index("dialogue")

    def test_popups_wait_while_a_dialogue_is_open(self, monkeypatch):
        """No popup times out or starts under the dialogue."""
        from rsp.rendering import core

        r, game, calls = self._renderer_and_game(dialogue_open=True)
        monkeypatch.setattr(core.UnifiedRenderer, "render", lambda *a, **k: None)
        r._render_dialogue_and_popups(_console(), game)
        assert "update" not in calls

    def test_popups_update_when_no_dialogue_is_open(self, monkeypatch):
        r, game, calls = self._renderer_and_game(dialogue_open=False)
        r._render_dialogue_and_popups(_console(), game)
        assert calls == ["update", "popup"]


class TestSettings:
    def _menu(self, mode):
        from rsp.ui.menu_settings import SettingsMenu

        settings = GameSettings()
        settings.graphics_mode = mode
        settings.save_settings = Mock()
        return SettingsMenu(settings, menu_background=Mock())

    def test_achievement_popups_can_be_switched_off_in_both_modes(self):
        for mode in ("graphics", "glyph"):
            menu = self._menu(mode)
            keys = [o.get("key") for o in menu.options]
            assert "show_achievement_popups" in keys
            menu.selected_option = keys.index("show_achievement_popups")
            before = menu.settings.show_achievement_popups
            menu._adjust_setting(1)
            assert menu.settings.show_achievement_popups is (not before)

    def test_every_option_fits_above_the_restart_note(self):
        menu = self._menu("graphics")
        boxes = []
        real = menu._render_right_side_box

        def capture(*a, **k):
            box = real(*a, **k)
            boxes.append(box)
            return box

        menu._render_right_side_box = capture
        menu._has_background = Mock(return_value=True)
        console = _console()
        menu.render(console)
        box = boxes[0]
        note_row = box["bottom"] - menu.RESTART_NOTE_ROWS_UP
        last_value_row = menu.option_row(len(menu.options) - 1, box["top"]) + 1
        assert last_value_row < note_row

    def test_mouse_rows_match_the_drawn_rows(self):
        menu = self._menu("graphics")
        top = 2
        for i in range(len(menu.options)):
            assert menu.option_row(i, top) >= top + 5


class TestAchievementsScreen:
    def test_every_category_is_listed(self):
        from rsp.systems.achievements import ALL_ACHIEVEMENTS as ACHIEVEMENTS
        from rsp.ui.menu_achievements import AchievementsMenu

        listed = {category for category, _ in AchievementsMenu.CATEGORIES}
        assert {a.category for a in ACHIEVEMENTS.values()} <= listed


class TestHelpText:
    def test_code_patch_is_not_called_a_stat_bonus(self):
        from rsp.ui.help_content import HelpContent

        (code_patch,) = [p for p in HelpContent.get_power_ups() if p[1] == "Code Patch"]
        assert "stat bonus" not in code_patch[2].lower()

    def test_graphical_help_matches_glyph_help(self):
        import inspect

        from rsp.ui import menu_help_graphics

        assert "Random stat bonus" not in inspect.getsource(menu_help_graphics)


class TestCodePatchDots:
    def test_map_help_shows_each_dot_count_in_its_colour(self):
        from unittest.mock import Mock

        from rsp.entities.base import Colors
        from rsp.rendering.state_markers import CODE_HACK_COLORS
        from rsp.ui.menu_help_graphics import GraphicalHelpMenu

        menu = GraphicalHelpMenu(Mock(), Mock())
        lines = menu._build_map_page()["text_lines"]
        digits = {text.strip(): color for _, _, text, color in lines if text.strip().isdigit()}
        for count, name in enumerate(CODE_HACK_COLORS, start=1):
            assert digits[str(count)] == Colors.get_color(name.upper())

    def test_inspecting_a_code_names_its_dots_in_graphics_mode(self):
        from types import SimpleNamespace

        from rsp.ui.info_panel import InfoProvider

        for mode, shown in (("graphics", True), ("glyph", False)):
            game = SimpleNamespace(settings=SimpleNamespace(graphics_mode=mode))
            info = InfoProvider._format_code_hack_info(
                game,
                {
                    "name": "Golden Code",
                    "description": "Unknown effect until used",
                    "details": "Color: Golden",
                    "color": (1, 2, 3),
                },
            )
            texts = [line["text"] for line in info["lines"]]
            assert ("Dots: 4" in texts) is shown


def test_tile_size_option_is_named_for_what_it_changes():
    from unittest.mock import Mock

    from rsp.ui.menu_settings import SettingsMenu

    settings = GameSettings()
    settings.graphics_mode = "graphics"
    names = {o["name"]: o.get("key") for o in SettingsMenu(settings, Mock()).options}
    assert names.get("Map Tile Size") == "ui_scale" and "UI Scale" not in names


class TestMapHelpExamples:
    """The map page teaches badges, the ring and code dots: it shows each one,
    drawn with the same textures as the map."""

    def _menu(self):
        import json

        from rsp.ui.menu_help_graphics import GraphicalHelpMenu

        tm = Mock()
        tm.tile_width = tm.tile_height = 64
        with open("graphics_tiles.json", encoding="utf-8") as f:
            tm.tile_mappings = json.load(f)
        ctx = Mock()
        ctx.sdl_window.size = (1920, 1080)
        menu = GraphicalHelpMenu(ctx, tm)
        menu._build_pages()
        menu.current_page = next(
            i for i, p in enumerate(menu.pages) if p["title"] == "READING THE MAP"
        )
        return menu, tm, ctx

    def test_page_draws_a_badge_the_ring_and_code_dots(self):
        menu, tm, ctx = self._menu()
        menu.render_sprites()
        tm.get_state_marker.assert_called_with("hostile")
        tm.get_player_ring.assert_called()
        tm.get_code_pips.assert_called()
        drawn = {c.args[0] for c in tm.get_tile.call_args_list}
        assert {"player", "codehack"} <= drawn

    def test_examples_sit_clear_of_the_text(self):
        menu, *_ = self._menu()
        page = menu.pages[menu.current_page]
        text_cells = {(x + i, y) for x, y, text, _ in page["text_lines"] for i in range(len(text))}
        for _, x, y in page["examples"]:
            # A 64 px tile at 1920x1080 covers about 3 columns and 3 rows
            box = {(x + dx, y + dy) for dx in range(3) for dy in range(3)}
            assert not box & text_cells


class TestSettingsGroups:
    """Options sit under Audio, Display and Notifications headers, a blank row
    between groups and none inside one, so all of them fit with room to spare."""

    def _menu(self, mode):
        from rsp.ui.menu_settings import SettingsMenu

        settings = GameSettings()
        settings.graphics_mode = mode
        settings.save_settings = Mock()
        return SettingsMenu(settings, menu_background=Mock())

    def test_groups_in_order(self):
        menu = self._menu("graphics")
        headers = [o["name"] for o in menu.options if o["type"] == "section_header"]
        assert headers == ["AUDIO", "DISPLAY", "NOTIFICATIONS"]
        group = None
        groups = {}
        for o in menu.options:
            if o["type"] == "section_header":
                group = o["name"]
            elif o.get("key"):
                groups[o["key"]] = group
        assert groups["master"] == groups["music_boost"] == "AUDIO"
        assert groups["graphics_mode"] == groups["ui_scale"] == groups["ui_color"] == "DISPLAY"
        assert groups["show_achievement_popups"] == "NOTIFICATIONS"
        assert groups["show_system_crash_warning"] == "NOTIFICATIONS"
        assert menu.options[-1]["name"] == "Back"

    def test_rows_never_overlap_and_fit_above_the_note(self):
        for mode in ("graphics", "glyph"):
            menu = self._menu(mode)
            top = 2
            used = set()
            for i, option in enumerate(menu.options):
                rows = set(menu.option_rows(i, top))
                assert not rows & used, (mode, option["name"])
                used |= rows
            bottom = 2 + (GameConfig.SCREEN_HEIGHT - 4) - 1
            assert max(used) < bottom - menu.RESTART_NOTE_ROWS_UP

    def test_room_for_two_more_options(self):
        menu = self._menu("graphics")
        last = max(menu.option_rows(len(menu.options) - 1, 2))
        note = 2 + (GameConfig.SCREEN_HEIGHT - 4) - 1 - menu.RESTART_NOTE_ROWS_UP
        assert note - last > 4

    def test_mouse_on_either_row_of_an_option_selects_it(self):
        menu = self._menu("graphics")
        menu._get_menu_layout_params = Mock(return_value={"use_background_layout": True})
        for i, option in enumerate(menu.options):
            for row in menu.option_rows(i, 2):
                event = Mock()
                event.tile.y = row
                expected = None if option["type"] == "section_header" else i
                assert menu._option_index_at(event) == expected, option["name"]

    def test_selection_starts_on_the_first_option_not_a_header(self):
        menu = self._menu("graphics")
        menu.selected_option = 5
        menu.reset_selection()
        assert menu.options[menu.selected_option].get("key") == "master"
