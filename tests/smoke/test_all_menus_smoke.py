#!/usr/bin/env python3
"""
All Menus Smoke Test

Renders each main menu screen to a test console and checks that its own
heading or options actually appear. Construction and navigation are covered
in tests/unit/test_menu_system.py.
"""

from unittest.mock import patch

import pytest
import tcod

from rsp.core.config import GameSettings
from rsp.ui.menu_about import AboutMenu
from rsp.ui.menu_help_lore import HelpMenu, LoreMenu
from rsp.ui.menus import MainMenu, SettingsMenu


def _console_text(console: tcod.console.Console) -> str:
    """Return the console characters as plain text, one line per row."""
    return "\n".join("".join(chr(ch) for ch in row) for row in console.rgba["ch"])


def _build_menu(name: str):
    if name == "main":
        return MainMenu()
    if name == "settings":
        settings = GameSettings()
        settings.graphics_mode = "glyph"
        return SettingsMenu(settings)
    if name == "about":
        return AboutMenu()
    if name == "help":
        return HelpMenu()
    return LoreMenu()


class TestAllMenusSmoke:
    """Smoke test for all menu screens."""

    def test_main_menu_has_expected_options(self):
        """MainMenu has expected options."""
        with patch("rsp.ui.menu_main.SaveGameManager.save_exists", return_value=False):
            menu = MainMenu()

        assert any("New Game" in opt for opt in menu.options)
        assert any("Settings" in opt for opt in menu.options)
        assert any("Exit" in opt for opt in menu.options)

    @pytest.mark.parametrize(
        "menu_name,expected_texts",
        [
            ("main", ["ROGUE SIGNAL PROTOCOL", "New Game"]),
            ("settings", ["SETTINGS", "Master Volume"]),
            ("about", ["ABOUT", "Rogue Signal Protocol"]),
            ("help", ["HELP", "MAP SYMBOLS"]),
            ("lore", ["RECOVERED DATA FRAGMENTS"]),
        ],
    )
    def test_menu_renders_its_content(self, menu_name, expected_texts):
        """Each menu draws its own heading and content to the console."""
        with patch("rsp.ui.menu_main.SaveGameManager.save_exists", return_value=False):
            menu = _build_menu(menu_name)
        console = tcod.console.Console(width=80, height=50)

        menu.render(console)

        text = _console_text(console)
        for expected in expected_texts:
            assert expected in text, f"{menu_name} menu did not render '{expected}'"
