"""
Help, Lore and Graphics Preview menu input tests.

GraphicalHelpMenu paging is covered by test_graphical_help.py and
test_graphical_help_navigation_fix.py.

Actions go through execute_action and real tcod events through handle_input, and every
test checks the exact resulting page, selection or mode.
"""

from unittest.mock import Mock

import pytest
import tcod.event

from rsp.core.config import GameSettings
from rsp.input.actions import InputAction
from tests.integration.input_test_utils import InputTestHelper


def _key(sym):
    return InputTestHelper.create_keyboard_event(sym)


class TestHelpMenu:
    @pytest.fixture
    def help_menu(self):
        from rsp.ui.menu_help_lore import HelpMenu

        return HelpMenu()

    def test_right_key_moves_to_next_page(self, help_menu):
        assert help_menu.total_pages > 1
        help_menu.handle_input(_key(tcod.event.KeySym.RIGHT))
        assert help_menu.current_page == 1

    def test_left_key_from_first_page_wraps_to_last(self, help_menu):
        help_menu.handle_input(_key(tcod.event.KeySym.LEFT))
        assert help_menu.current_page == help_menu.total_pages - 1

    def test_right_then_left_returns_to_start(self, help_menu):
        help_menu.execute_action(InputAction.MOVE_EAST)
        help_menu.execute_action(InputAction.MOVE_WEST)
        assert help_menu.current_page == 0

    def test_escape_returns_back(self, help_menu):
        assert help_menu.handle_input(_key(tcod.event.KeySym.ESCAPE)) == "back"

    def test_face_button_b_returns_back(self, help_menu):
        event = InputTestHelper.create_face_button_event("b", pressed=True)
        assert help_menu.handle_input(event) == "back"

    @pytest.mark.parametrize("page", range(4))
    def test_every_page_renders_its_title_and_content(self, help_menu, page):
        import tcod.console

        help_menu.current_page = page
        console = tcod.console.Console(80, 50, order="F")
        help_menu.render(console)
        rows = ["".join(chr(c) for c in console.ch[:, y]) for y in range(console.height)]
        assert f"(Page {page + 1}/{help_menu.total_pages})" in rows[1]
        assert sum(1 for r in rows[3:-4] if r.strip()) > 5, "page body is empty"

    def test_mouse_wheel_changes_page_and_right_click_goes_back(self, help_menu):
        help_menu.handle_mouse_wheel(tcod.event.MouseWheel(0, -1))
        assert help_menu.current_page == 1
        help_menu.handle_mouse_wheel(tcod.event.MouseWheel(0, 1))
        assert help_menu.current_page == 0
        click = tcod.event.MouseButtonDown((0, 0), (40, 25), tcod.event.MouseButton.RIGHT)
        assert help_menu.handle_mouse_click(click) == "back"
        middle = tcod.event.MouseButtonDown((0, 0), (40, 25), tcod.event.MouseButton.MIDDLE)
        assert help_menu.handle_mouse_click(middle) == ""


class TestLoreMenu:
    """LoreMenu with three fragments discovered in memory (nothing saved)."""

    @pytest.fixture
    def lore_menu(self):
        from rsp.ui.menu_help_lore import LoreMenu
        from rsp.utils.story import StoryFragmentManager

        menu = LoreMenu()
        manager = StoryFragmentManager()
        manager.discovered_fragments = [0, 1, 2]
        menu.story_fragment_manager = manager
        assert len(manager.get_discovered_fragments()) == 3
        return menu

    def test_down_key_moves_selection_and_clamps(self, lore_menu):
        for expected in (1, 2, 2):
            lore_menu.handle_input(_key(tcod.event.KeySym.DOWN))
            assert lore_menu.lore_viewer_selection == expected

    def test_up_key_moves_selection_and_clamps(self, lore_menu):
        lore_menu.lore_viewer_selection = 1
        for expected in (0, 0):
            lore_menu.handle_input(_key(tcod.event.KeySym.UP))
            assert lore_menu.lore_viewer_selection == expected

    def test_dpad_down_moves_selection(self, lore_menu):
        lore_menu.handle_input(InputTestHelper.create_dpad_event("down", pressed=True))
        assert lore_menu.lore_viewer_selection == 1

    def test_enter_opens_reading_and_escape_returns_to_list(self, lore_menu):
        assert lore_menu.handle_input(_key(tcod.event.KeySym.RETURN)) == ""
        assert lore_menu.lore_viewer_mode == "reading"
        assert lore_menu.handle_input(_key(tcod.event.KeySym.ESCAPE)) == ""
        assert lore_menu.lore_viewer_mode == "list"

    def test_navigation_ignored_while_reading(self, lore_menu):
        lore_menu.lore_viewer_mode = "reading"
        lore_menu.handle_input(_key(tcod.event.KeySym.DOWN))
        assert lore_menu.lore_viewer_selection == 0
        assert lore_menu.lore_viewer_mode == "reading"

    def test_escape_in_list_returns_back(self, lore_menu):
        assert lore_menu.handle_input(_key(tcod.event.KeySym.ESCAPE)) == "back"

    def test_reading_view_renders_selected_fragment(self, lore_menu):
        import tcod.console

        lore_menu.lore_viewer_selection = 1
        lore_menu.lore_viewer_mode = "reading"
        console = tcod.console.Console(80, 50, order="F")
        lore_menu.render(console)
        _, text = lore_menu.story_fragment_manager.get_discovered_fragments()[1]
        screen = "".join(chr(c) for c in console.ch.T.flatten())
        first_word = text.split()[0]
        assert first_word in screen

    def test_no_fragments_escape_returns_back(self):
        from rsp.ui.menu_help_lore import LoreMenu
        from rsp.utils.story import StoryFragmentManager

        menu = LoreMenu()
        manager = StoryFragmentManager()
        manager.discovered_fragments = []
        menu.story_fragment_manager = manager
        assert menu.handle_input(_key(tcod.event.KeySym.RETURN)) == ""
        assert menu.lore_viewer_mode == "list"
        assert menu.handle_input(_key(tcod.event.KeySym.ESCAPE)) == "back"

    def test_hover_selects_fragment_row(self, lore_menu):
        # Rows start at y=5 and each fragment takes 3 lines (menu_help_lore.handle_mouse_motion)
        lore_menu.handle_mouse_motion(tcod.event.MouseMotion((0, 0), (0, 0), (10, 11)))
        assert lore_menu.lore_viewer_selection == 2
        lore_menu.handle_mouse_motion(tcod.event.MouseMotion((0, 0), (0, 0), (10, 40)))
        assert lore_menu.lore_viewer_selection == 2  # below the list: unchanged

    def test_wheel_ignored_while_reading(self, lore_menu):
        lore_menu.lore_viewer_mode = "reading"
        lore_menu.handle_mouse_wheel(tcod.event.MouseWheel(0, -1))
        assert lore_menu.lore_viewer_selection == 0


class TestGraphicalHelpMenu:
    """Paging is covered in test_graphical_help.py; this checks the action mapping."""

    @pytest.fixture
    def help_menu(self):
        import tcod.console

        from rsp.ui.menu_help_graphics import GraphicalHelpMenu

        settings = GameSettings()
        settings.graphics_mode = "graphics"
        context = Mock()
        context.sdl_renderer = Mock()
        context.recommended_console_size = Mock(return_value=(1280, 800))
        context.sdl_window.size = (1280, 800)
        tile_manager = Mock()
        tile_manager.tile_width = 20
        tile_manager.tile_height = 32
        menu = GraphicalHelpMenu(context, tile_manager)
        menu.render(tcod.console.Console(80, 50))  # builds the pages
        assert len(menu.pages) > 1
        return menu

    def test_actions_page_and_exit(self, help_menu):
        assert help_menu.execute_action(InputAction.NAVIGATE_RIGHT) == ""
        assert help_menu.current_page == 1
        help_menu.execute_action(InputAction.NAVIGATE_DOWN)
        assert help_menu.current_page == 1
        help_menu.execute_action(InputAction.MOVE_WEST)
        assert help_menu.current_page == 0
        assert help_menu.execute_action(InputAction.CANCEL) == "back"
        assert help_menu.execute_action(InputAction.WAIT) == ""  # unmapped action: no-op
        assert help_menu.current_page == 0


class TestGraphicsPreviewMenu:
    @pytest.fixture
    def graphics_menu(self):
        from rsp.rendering.tiles import TileManager
        from rsp.ui.menu_graphics_preview import GraphicsPreviewMenu

        context = Mock()
        context.sdl_renderer = None
        settings = GameSettings()
        settings.graphics_mode = "glyph"
        return GraphicsPreviewMenu(context, settings, TileManager(context, settings))

    def test_up_down_change_entity(self, graphics_menu):
        count = len(graphics_menu.entity_types)
        assert count > 1
        graphics_menu.execute_action(InputAction.NAVIGATE_DOWN)
        assert graphics_menu.current_entity_index == 1
        graphics_menu.execute_action(InputAction.NAVIGATE_UP)
        graphics_menu.execute_action(InputAction.NAVIGATE_UP)
        assert graphics_menu.current_entity_index == count - 1

    def test_right_cycles_variant(self, graphics_menu):
        index = next(
            (
                i
                for i, (_, key, _) in enumerate(graphics_menu.entity_types)
                if len(graphics_menu.variants.get(key, [])) > 1
            ),
            None,
        )
        if index is None:
            pytest.skip("no entity with more than one variant in this build")
        graphics_menu.current_entity_index = index
        key = graphics_menu.entity_types[index][1]
        before = graphics_menu.selected_variants[key]
        graphics_menu.execute_action(InputAction.NAVIGATE_RIGHT)
        assert graphics_menu.selected_variants[key] != before

    def test_cancel_exits(self, graphics_menu):
        assert graphics_menu.execute_action(InputAction.CANCEL) == "exit"

    def test_left_cycles_variant_back_and_space_cycles_alert_state(self, graphics_menu):
        index = next(
            (
                i
                for i, (_, key, _) in enumerate(graphics_menu.entity_types)
                if len(graphics_menu.variants.get(key, [])) > 1
            ),
            None,
        )
        if index is None:
            pytest.skip("no entity with more than one variant in this build")
        graphics_menu.current_entity_index = index
        key = graphics_menu.entity_types[index][1]
        start = graphics_menu.selected_variants[key]
        graphics_menu.execute_action(InputAction.NAVIGATE_RIGHT)
        graphics_menu.execute_action(InputAction.NAVIGATE_LEFT)
        assert graphics_menu.selected_variants[key] == start

        alert = graphics_menu.alert_color_index
        graphics_menu.execute_action(InputAction.WAIT)
        assert graphics_menu.alert_color_index != alert
