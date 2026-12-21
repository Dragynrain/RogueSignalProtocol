"""
Main menu system with a real (hidden) TCOD context.

Builds every menu through initialize_game_systems and renders the main, settings and help
menus once, which catches context/variable-shadowing and render crashes that menu unit tests
built without a context miss. Navigation is covered by test_input_main_menu.py.
"""

import tcod.console
import tcod.context
import tcod.tileset

from rsp.core.config import GameSettings
from rsp.core.loop import initialize_game_systems
from rsp.input.actions import InputContext
from rsp.systems.audio import NullSoundManager
from rsp.ui.menus import MainMenu, MenuBackground


def test_initialize_game_systems_and_render_menus():
    tileset = tcod.tileset.load_truetype_font("KreativeSquare.ttf", tile_width=16, tile_height=16)
    context = tcod.context.new(
        width=80,
        height=50,
        tileset=tileset,
        title="Test Menu",
        sdl_window_flags=tcod.lib.SDL_WINDOW_HIDDEN,
    )
    try:
        settings = GameSettings()
        menus = initialize_game_systems(
            settings, context, MenuBackground(context, settings), NullSoundManager(settings)
        )
        assert {"main_menu", "settings_menu", "help_menu"} <= set(menus)

        console = tcod.console.Console(80, 50)
        for name in ("main_menu", "settings_menu", "help_menu"):
            console.clear()
            menus[name].render(console)
            drawn = "".join(chr(c) for c in console.ch.flatten() if c > 32)
            assert drawn, f"{name} drew nothing"

        main_menu = menus["main_menu"]
        assert 0 <= main_menu.selected_option < len(main_menu.options)
    finally:
        context.close()


def test_button_repeat_is_none_when_no_button_held():
    menu = MainMenu()
    assert menu.gamepad_handler.get_button_repeat_action(InputContext.MAIN_MENU) is None
