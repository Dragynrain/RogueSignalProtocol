"""
Integration tests for dynamic help text system.

Verifies that:
1. Screens use dynamic help functions (not hardcoded strings)
2. Remapping keys/buttons changes help text in actual screens
3. Custom bindings take priority over defaults in help display

Uses minimal mocking - creates real menu instances and InputMapper.
"""

import pytest
import tcod
import tcod.event

from rsp.core.config import GameSettings
from rsp.input.actions import InputAction, InputContext
from rsp.input.device_tracker import InputDeviceType, set_last_device
from rsp.input.mappings import InputMapper


@pytest.fixture(autouse=True)
def _keyboard_device():
    """Help text depends on the last-used device; never leak a gamepad setting to other tests."""
    set_last_device(InputDeviceType.KEYBOARD)
    yield
    set_last_device(InputDeviceType.KEYBOARD)


def _rendered_lines(console):
    return [
        "".join(chr(c) if c > 0 else " " for c in console.ch[y]).rstrip()
        for y in range(console.height)
    ]


CB = tcod.sdl.joystick.ControllerButton


class TestRenderedHelpText:
    """The footer help line each screen renders must show the player's current binding."""

    def _render(self, menu):
        console = tcod.console.Console(80, 50)
        menu.render(console)
        return _rendered_lines(console)

    def test_main_menu_footer_shows_remapped_confirm_key(self):
        from rsp.ui.menu_main import MainMenu

        menu = MainMenu()
        assert any("Select: Enter" in line for line in self._render(menu))

        menu.input_mapper.add_keyboard_binding(
            InputAction.CONFIRM, tcod.event.KeySym.SPACE, InputContext.GAMEPLAY
        )

        assert any("Select: Space" in line for line in self._render(menu))

    def test_achievements_footer_shows_remapped_cancel_key(self):
        from rsp.ui.menu_achievements import AchievementsMenu

        menu = AchievementsMenu()
        menu.input_mapper.add_keyboard_binding(
            InputAction.CANCEL, tcod.event.KeySym.BACKSPACE, InputContext.GAMEPLAY
        )

        assert any("Back: Backspace" in line for line in self._render(menu))

    def test_settings_footer_shows_remapped_cancel_button(self):
        from rsp.ui.menu_settings import SettingsMenu

        menu = SettingsMenu(GameSettings())
        menu.input_mapper.add_gamepad_binding(InputAction.CANCEL, CB.Y, InputContext.SETTINGS_MENU)
        set_last_device(InputDeviceType.GAMEPAD)

        assert any("Back: Y" in line for line in self._render(menu))

    def test_about_footer_shows_remapped_confirm_button(self):
        from rsp.ui.menu_about import AboutMenu

        menu = AboutMenu()
        menu.input_mapper.add_gamepad_binding(InputAction.CONFIRM, CB.X, InputContext.ABOUT_MENU)
        set_last_device(InputDeviceType.GAMEPAD)

        assert any("Open: X" in line for line in self._render(menu))


class TestCustomBindingPriority:
    """Test that custom bindings appear first in help text."""

    def test_custom_keyboard_binding_shown_first(self):
        """Verify custom keyboard binding takes priority in help hint."""
        mapper = InputMapper()

        # Get default hint - could be Space, Numpad 5, or . depending on JSON order
        default = mapper.get_key_hint(InputAction.WAIT)
        # Verify it's one of the valid WAIT keys (not the custom one we'll add)
        valid_wait_keys = ["Space", "Numpad 5", "."]
        assert default in valid_wait_keys, f"Expected one of {valid_wait_keys}, got {default}"

        # Add custom binding for WAIT = T
        mapper.add_keyboard_binding(InputAction.WAIT, tcod.event.KeySym.T, InputContext.GAMEPLAY)

        # T should now be shown first (custom takes priority over defaults)
        new_hint = mapper.get_key_hint(InputAction.WAIT)
        assert new_hint == "T", f"Custom binding 'T' should take priority, got '{new_hint}'"


class TestHelpHintFunctions:
    """Test the game_help_hints module functions with real mappers."""

    def test_get_main_menu_help_uses_mapper_bindings(self):
        """Verify get_main_menu_help uses provided mapper's bindings."""
        from rsp.ui.help_hints import get_main_menu_help

        mapper = InputMapper()

        # Get default help
        default_help = get_main_menu_help(False, mapper)
        assert "Enter" in default_help

        # Remap CONFIRM to Space
        mapper.add_keyboard_binding(
            InputAction.CONFIRM, tcod.event.KeySym.SPACE, InputContext.GAMEPLAY
        )

        # Get updated help
        new_help = get_main_menu_help(False, mapper)
        assert "Space" in new_help

    def test_get_settings_menu_help_uses_mapper_bindings(self):
        """Verify get_settings_menu_help uses provided mapper's bindings."""
        from rsp.ui.help_hints import get_settings_menu_help

        mapper = InputMapper()

        # Remap CANCEL to Tab
        mapper.add_keyboard_binding(
            InputAction.CANCEL, tcod.event.KeySym.TAB, InputContext.GAMEPLAY
        )

        help_text = get_settings_menu_help(False, mapper)

        # Should include Tab now
        assert "Tab" in help_text

    def test_get_achievements_help_uses_mapper_bindings(self):
        """Verify get_achievements_help uses provided mapper's bindings."""
        from rsp.ui.help_hints import get_achievements_help

        mapper = InputMapper()

        # Remap CANCEL to Backspace
        mapper.add_keyboard_binding(
            InputAction.CANCEL, tcod.event.KeySym.BACKSPACE, InputContext.GAMEPLAY
        )

        help_text = get_achievements_help(mapper)

        # Should include Backspace
        assert "Backspace" in help_text

    def test_get_inventory_help_uses_default_mapper(self):
        """Verify get_inventory_help works without explicit mapper."""
        from rsp.ui.help_hints import get_inventory_help

        # Should work without passing mapper
        help_text = get_inventory_help()

        # Should have default bindings
        assert "Enter" in help_text or "A" in help_text
        assert "ESC" in help_text.upper() or "B" in help_text


class TestHelpTextOverflow:
    """Test that long key names don't break layout."""

    def test_long_key_name_is_shown(self):
        """A long key name (Backspace) is shown in compact help."""
        from rsp.ui.help_hints import get_settings_menu_help

        mapper = InputMapper()

        # Remap to long key names
        mapper.add_keyboard_binding(
            InputAction.CANCEL, tcod.event.KeySym.BACKSPACE, InputContext.GAMEPLAY
        )

        help_text = get_settings_menu_help(True, mapper)  # Compact mode
        assert "Backspace" in help_text


class TestEdgeCases:
    """Test edge cases that could cause bugs."""

    def test_none_mapper_uses_default(self):
        """Verify passing None mapper uses default singleton."""
        from rsp.ui.help_hints import get_main_menu_help

        # Should not crash when mapper is None
        help_text = get_main_menu_help(False, None)
        assert "Enter" in help_text  # Default binding

    def test_unbound_button_hint_is_question_mark(self):
        """CONFIRM has no gamepad binding in GAMEPLAY, so its hint is the '?' fallback."""
        mapper = InputMapper()

        assert mapper.get_button_hint(InputAction.CONFIRM, InputContext.GAMEPLAY) == "?"


class TestFullRemapScenario:
    """Test realistic remap scenarios end-to-end."""

    def test_swap_a_b_buttons_across_menus(self):
        """Simulate user swapping A and B buttons in settings."""

        settings = GameSettings()

        # Create menus sharing same settings context
        # (In real game, they'd share InputMapper loaded from settings)

        CB = tcod.sdl.joystick.ControllerButton

        # User remaps in controls menu - simulate by loading custom bindings
        custom_gamepad = {
            "MAIN_MENU": {
                "CONFIRM": ["B"],
                "CANCEL": ["A"],
            },
            "SETTINGS_MENU": {
                "CONFIRM": ["B"],
                "CANCEL": ["A"],
            },
            "ABOUT_MENU": {
                "CONFIRM": ["B"],
                "CANCEL": ["A"],
            },
        }

        # Create mapper with swapped bindings
        mapper = InputMapper()
        mapper.load_custom_bindings({}, custom_gamepad)

        # Verify CONFIRM is now B in all contexts
        assert mapper.get_button_hint(InputAction.CONFIRM, InputContext.MAIN_MENU) == "B"
        assert mapper.get_button_hint(InputAction.CONFIRM, InputContext.SETTINGS_MENU) == "B"
        assert mapper.get_button_hint(InputAction.CONFIRM, InputContext.ABOUT_MENU) == "B"

        # Verify CANCEL is now A in all contexts
        assert mapper.get_button_hint(InputAction.CANCEL, InputContext.MAIN_MENU) == "A"
        assert mapper.get_button_hint(InputAction.CANCEL, InputContext.SETTINGS_MENU) == "A"
        assert mapper.get_button_hint(InputAction.CANCEL, InputContext.ABOUT_MENU) == "A"

    def test_remap_movement_keys_wasd_to_hjkl(self):
        """Simulate user remapping WASD to HJKL (vim-style)."""
        mapper = InputMapper()

        # Remap movement keys
        custom_keyboard = {
            "GAMEPLAY": {
                "MOVE_NORTH": ["K"],
                "MOVE_SOUTH": ["J"],
                "MOVE_EAST": ["L"],
                "MOVE_WEST": ["H"],
            }
        }
        mapper.load_custom_bindings(custom_keyboard, {})

        # Verify new bindings take priority
        assert mapper.get_key_hint(InputAction.MOVE_NORTH) == "K"
        assert mapper.get_key_hint(InputAction.MOVE_SOUTH) == "J"
        assert mapper.get_key_hint(InputAction.MOVE_EAST) == "L"
        assert mapper.get_key_hint(InputAction.MOVE_WEST) == "H"
