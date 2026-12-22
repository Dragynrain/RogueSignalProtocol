"""Mouse interaction across menus and in-game contexts, using real tcod mouse events.

Menu handlers read event.tile (set by MenuMouseHandler.convert_to_tile_coords in the game loop).
"""

from unittest.mock import Mock, patch

import pytest
import tcod.event

from rsp.combat.inventory import InventoryItem
from rsp.core.config import GameSettings
from rsp.input.handler import InputHandler
from rsp.ui.menu_about import AboutMenu
from rsp.ui.menu_help_lore import LoreMenu
from rsp.ui.menu_main import MainMenu
from rsp.ui.menu_settings import SettingsMenu
from rsp.utils.story import StoryFragmentManager
from tests.fixtures.standard_patterns import create_basic_game_environment

LEFT = tcod.event.MouseButton.LEFT
RIGHT = tcod.event.MouseButton.RIGHT


def click(x, y, button=LEFT):
    return tcod.event.MouseButtonDown((x, y), (x, y), button)


def motion(x, y):
    return tcod.event.MouseMotion((x, y), (0, 0), (x, y), (0, 0))


@pytest.fixture
def main_menu():
    menu = MainMenu(background=None)
    menu.refresh_options(show_continue=False, active_game=None)
    menu.selected_option = 0
    return menu


def _row(menu, index):
    return menu._get_options_start_y() + index * menu._get_options_spacing()


class TestMainMenuMouse:
    def test_hover_changes_selection(self, main_menu):
        main_menu.handle_mouse_motion(motion(40, _row(main_menu, 1)))

        assert main_menu.selected_option == 1

    def test_hover_below_menu_keeps_selection(self, main_menu):
        main_menu.selected_option = 1
        main_menu.handle_mouse_motion(motion(40, _row(main_menu, len(main_menu.options)) + 5))

        assert main_menu.selected_option == 1

    def test_hover_above_menu_keeps_selection(self, main_menu):
        main_menu.selected_option = 2

        result = main_menu.handle_mouse_motion(motion(40, _row(main_menu, 0) - 3))

        assert result == ""
        assert main_menu.selected_option == 2

    @pytest.mark.parametrize(
        "label", ["Settings", "Controls", "Help", "Achievements", "About", "Exit"]
    )
    def test_left_click_returns_same_command_as_enter(self, main_menu, label):
        index = main_menu.options.index(label)
        main_menu.selected_option = index
        with patch("rsp.ui.menu_main.SaveGameManager.save_exists", return_value=False):
            expected = main_menu.select_current_option()
            main_menu.selected_option = 0

            result = main_menu.handle_mouse_click(click(40, _row(main_menu, index)))

        assert result == expected
        assert result != ""
        assert main_menu.selected_option == index

    def test_left_click_off_the_list_does_nothing(self, main_menu):
        with patch("rsp.ui.menu_main.SaveGameManager.save_exists", return_value=False):
            result = main_menu.handle_mouse_click(click(40, _row(main_menu, 0) - 3))

        assert result == ""
        assert main_menu.selected_option == 0

    def test_right_click_does_nothing(self, main_menu):
        """Right-click on the main menu is ignored (no accidental exit)."""
        assert main_menu.handle_mouse_click(click(40, 25, RIGHT)) == ""


class TestOtherMenusMouse:
    def test_settings_right_click_goes_back(self):
        menu = SettingsMenu(GameSettings(), menu_background=None, sound_manager=None)

        assert menu.handle_mouse_click(click(40, 25, RIGHT)) == "back"

    def test_settings_wheel_moves_to_next_selectable_option(self):
        menu = SettingsMenu(GameSettings(), menu_background=None, sound_manager=None)
        start = menu.selected_option
        expected = start + 1
        while menu.options[expected].get("type") in ("section_header", "separator"):
            expected += 1

        assert menu.handle_mouse_wheel(tcod.event.MouseWheel(0, -1)) == ""
        assert menu.selected_option == expected

        menu.handle_mouse_wheel(tcod.event.MouseWheel(0, 1))
        assert menu.selected_option == start

    def test_about_right_click_goes_back(self):
        assert AboutMenu(background=None).handle_mouse_click(click(40, 25, RIGHT)) == "back"

    def test_lore_right_click_goes_back(self):
        assert LoreMenu().handle_right_click(click(40, 25, RIGHT)) == "back"

    def test_lore_wheel_moves_fragment_selection(self):
        menu = LoreMenu()
        manager = StoryFragmentManager()
        manager.discovered_fragments = [0, 1, 2]  # in memory only, nothing saved
        menu.story_fragment_manager = manager
        menu.lore_viewer_mode = "list"
        menu.lore_viewer_selection = 0

        menu.handle_mouse_wheel(tcod.event.MouseWheel(0, -1))
        menu.handle_mouse_wheel(tcod.event.MouseWheel(0, -1))
        assert menu.lore_viewer_selection == 2

        menu.handle_mouse_wheel(tcod.event.MouseWheel(0, -1))
        assert menu.lore_viewer_selection == 2  # clamped at the last fragment

        menu.handle_mouse_wheel(tcod.event.MouseWheel(0, 1))
        assert menu.lore_viewer_selection == 1


@pytest.fixture
def game():
    eng = create_basic_game_environment()
    if eng.dialogue_state.is_active():
        eng.dialogue_state.close()
    return eng


class TestInGameMouse:
    def test_inventory_wheel_scrolls(self, game):
        game.show_inventory = True
        game.inventory_scroll_offset = 0
        for i in range(5):
            game.player.inventory_manager.items.append(
                InventoryItem(f"Test Item {i}", "code_hack", "Test description")
            )
        handler = InputHandler(game, renderer=None)

        assert handler.handle_mouse_wheel(tcod.event.MouseWheel(0, -1)) is True
        assert game.inventory_scroll_offset > 0

    def test_lore_viewer_wheel_routes_to_shared_lore_menu(self, game):
        game.show_lore_viewer = True
        lore_menu = Mock()
        lore_menu.handle_mouse_wheel = Mock(return_value="")
        renderer = Mock()
        renderer._get_or_create_lore_menu = Mock(return_value=lore_menu)
        handler = InputHandler(game, renderer)

        handler.handle_mouse_wheel(tcod.event.MouseWheel(0, -1))

        lore_menu.handle_mouse_wheel.assert_called_once()

    def test_wheel_not_handled_in_gameplay(self, game):
        handler = InputHandler(game, renderer=None)

        assert handler.handle_mouse_wheel(tcod.event.MouseWheel(0, -1)) is False

    def test_left_click_during_dialogue_does_not_reach_inventory(self, game):
        """A left click while a dialogue is up goes to the dialogue, not the screen under it."""
        from rsp.ui.dialogue import DialogueBox

        dialogue = DialogueBox(
            title="Test",
            message="Test message",
            options=["OK"],
            valid_keys=[tcod.event.KeySym(ord("y"))],
            title_color=(255, 255, 255),
            message_color=(255, 255, 255),
            border_color=(255, 255, 255),
            bg_color=(0, 0, 0),
            format_data={},
        )
        game.dialogue_state.show(dialogue)
        game.show_inventory = True
        game.inventory_selection = 0
        handler = InputHandler(game, renderer=None)
        handler._handle_inventory_left_click = Mock(return_value=True)

        handler.handle_mouse_click(click(2, 2))

        handler._handle_inventory_left_click.assert_not_called()
        assert game.show_inventory is True


def _row_of(console, text):
    for y in range(console.height):
        line = "".join(chr(c) if c > 0 else " " for c in console.ch[y])
        if text in line:
            return y
    raise AssertionError(f"{text!r} not rendered")


class TestHoverMatchesRenderedRows:
    """Hovering the row where an option is drawn must select that option."""

    def test_settings_hover_selects_the_rendered_option(self):
        menu = SettingsMenu(GameSettings(), menu_background=None, sound_manager=None)
        console = tcod.console.Console(80, 50)
        menu.render(console)
        targets = [
            i
            for i, o in enumerate(menu.options)
            if o.get("type") not in ("section_header", "separator") and o.get("name")
        ][1:4]

        for index in targets:
            y = _row_of(console, menu.options[index]["name"])
            menu.handle_mouse_motion(motion(40, y))
            assert menu.selected_option == index, menu.options[index]["name"]

    def test_about_hover_selects_the_rendered_option(self):
        menu = AboutMenu(background=None)
        console = tcod.console.Console(80, 50)
        menu.render(console)
        menu.selected_option = 0
        last = len(menu.options) - 1
        label = menu.options[last] if isinstance(menu.options[last], str) else None
        assert label, "About options are expected to be plain labels"

        menu.handle_mouse_motion(motion(40, _row_of(console, label)))

        assert menu.selected_option == last
