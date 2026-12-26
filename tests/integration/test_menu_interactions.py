#!/usr/bin/env python3
"""
Integration tests for menu interactions.

Tests mouse and keyboard interactions with menus:
- Volume slider clicks
- Menu navigation with mouse
- Settings toggles
- Hover highlighting
"""

from unittest.mock import Mock, patch

import pytest
import tcod

from rsp.core.config import GameConfig, GameSettings
from rsp.ui.menus import MainMenu, SettingsMenu


class TestMenuMouseInteractions:
    """Test menu mouse interaction functionality."""

    def test_settings_menu_volume_click_increases(self):
        """Clicking right side of volume slider increases volume."""
        with patch("rsp.systems.audio.SoundManager"):
            settings = GameSettings()
            settings.set_volume_percent("master", 50)

            menu = SettingsMenu(settings)

            # Create mock mouse click event on right side of volume bar
            # Volume bars are at content_left + 18, length 20
            # Right side = bar_x + 15 (middle is at 10)
            layout = menu._get_menu_layout_params()
            if layout["use_background_layout"]:
                box_left = GameConfig.SCREEN_WIDTH - 32
                bar_x = box_left + 3 + 18
            else:
                box_left = (GameConfig.SCREEN_WIDTH - 40) // 2
                bar_x = box_left + 2 + 18

            # Click on right side (should increase)
            click_x = bar_x + 15
            # Master Volume's name row; box_top = (50-46)//2 = 2 (menu_height=46)
            master = next(i for i, o in enumerate(menu.options) if o.get("key") == "master")
            click_y = menu.option_row(master, 2)

            event = Mock()
            event.button = tcod.event.MouseButton.LEFT  # Required for handle_mouse_click dispatch
            event.tile = Mock()
            event.tile.x = click_x
            event.tile.y = click_y
            event.position = Mock()
            event.position.x = click_x
            event.position.y = click_y

            # First select the volume option with mouse motion
            menu.handle_mouse_motion(event)
            assert menu.selected_option == master

            # Then click it
            initial_volume = settings.get_volume_percent("master")
            menu.handle_mouse_click(event)

            # Volume should increase by 5%
            assert settings.get_volume_percent("master") == initial_volume + 5

    def test_settings_menu_volume_click_decreases(self):
        """Clicking left side of volume slider decreases volume."""
        with patch("rsp.systems.audio.SoundManager"):
            settings = GameSettings()
            settings.set_volume_percent("master", 50)

            menu = SettingsMenu(settings)

            # Create mock mouse click event on left side of volume bar
            # Must match the actual box calculation in game_menus.py
            layout = menu._get_menu_layout_params()
            if layout["use_background_layout"]:
                box_width = 28
                box_right = GameConfig.SCREEN_WIDTH - 2 - 3
                box_left = box_right - box_width
                content_left = box_left + 1
                bar_start_x = content_left + 1
                bar_content_start = bar_start_x + 4
                bar_length = 8
            else:
                box_width = 50  # Fixed: was 40, should be 50
                box_left = (GameConfig.SCREEN_WIDTH - box_width) // 2
                content_left = box_left + 2
                bar_start_x = content_left + 18
                bar_content_start = bar_start_x + 4
                bar_length = 14

            bar_content_end = bar_content_start + bar_length - 1
            bar_mid = (bar_content_start + bar_content_end) // 2

            # Click on left side (definitely before midpoint, should decrease)
            click_x = bar_content_start + 1
            # Master Volume's name row; box_top = (50-46)//2 = 2 (menu_height=46)
            master = next(i for i, o in enumerate(menu.options) if o.get("key") == "master")
            click_y = menu.option_row(master, 2)

            event = Mock()
            event.button = tcod.event.MouseButton.LEFT  # Required for handle_mouse_click dispatch
            event.tile = Mock()
            event.tile.x = click_x
            event.tile.y = click_y
            event.position = Mock()
            event.position.x = click_x
            event.position.y = click_y

            # First select the volume option with mouse motion
            menu.handle_mouse_motion(event)
            assert menu.selected_option == master

            # Then click it
            initial_volume = settings.get_volume_percent("master")
            menu.handle_mouse_click(event)

            # Volume should decrease by 5%
            assert settings.get_volume_percent("master") == initial_volume - 5

    def test_settings_menu_volume_respects_bounds(self):
        """Volume slider clicks respect 0-100% bounds."""
        with patch("rsp.systems.audio.SoundManager"):
            settings = GameSettings()

            # Test lower bound
            settings.set_volume_percent("master", 0)
            menu = SettingsMenu(settings)

            # Calculate bar position (must match game_menus.py)
            layout = menu._get_menu_layout_params()
            if layout["use_background_layout"]:
                box_width = 28
                box_right = GameConfig.SCREEN_WIDTH - 2 - 3
                box_left = box_right - box_width
                content_left = box_left + 1
                bar_start_x = content_left + 1
                bar_content_start = bar_start_x + 4
                bar_length = 8
            else:
                box_width = 50  # Fixed: was 40, should be 50
                box_left = (GameConfig.SCREEN_WIDTH - box_width) // 2
                content_left = box_left + 2
                bar_start_x = content_left + 18
                bar_content_start = bar_start_x + 4
                bar_length = 14

            bar_content_end = bar_content_start + bar_length - 1

            # Click left side when at 0%
            event = Mock()
            event.button = tcod.event.MouseButton.LEFT  # Required for handle_mouse_click dispatch
            event.tile = Mock()
            event.tile.x = bar_content_start + 1
            event.tile.y = 12
            event.position = Mock()
            event.position.x = bar_content_start + 1
            event.position.y = 12

            menu.handle_mouse_motion(event)
            menu.handle_mouse_click(event)

            # Should stay at 0%
            assert settings.get_volume_percent("master") == 0

            # Test upper bound
            settings.set_volume_percent("master", 100)
            menu = SettingsMenu(settings)

            # Click right side when at 100%
            event.tile.x = bar_content_end - 1
            event.position.x = bar_content_end - 1

            menu.handle_mouse_motion(event)
            menu.handle_mouse_click(event)

            # Should stay at 100%
            assert settings.get_volume_percent("master") == 100

    def test_settings_menu_toggle_click(self):
        """Clicking toggle options changes their value."""
        with patch("rsp.systems.audio.SoundManager"):
            settings = GameSettings()
            initial_mode = settings.graphics_mode

            menu = SettingsMenu(settings)

            # Find graphics mode option (should be option 3)
            graphics_option_index = None
            for i, opt in enumerate(menu.options):
                if opt.get("key") == "graphics_mode":
                    graphics_option_index = i
                    break

            assert graphics_option_index is not None, "Graphics mode option not found"

            # Create click event on graphics toggle
            # Calculate correct Y position based on layout
            layout = menu._get_menu_layout_params()
            menu_height = GameConfig.SCREEN_HEIGHT - 4  # Matches actual Settings menu height
            box_top = (GameConfig.SCREEN_HEIGHT - menu_height) // 2
            option_y = menu.option_row(graphics_option_index, box_top)

            event = Mock()
            event.button = tcod.event.MouseButton.LEFT  # Required for handle_mouse_click dispatch
            event.tile = Mock()
            event.tile.x = 40  # Somewhere in the menu
            event.tile.y = option_y
            event.position = Mock()
            event.position.x = 40
            event.position.y = option_y

            # Select and click the option
            menu.handle_mouse_motion(event)
            menu.handle_mouse_click(event)

            # Graphics mode should toggle
            assert settings.graphics_mode != initial_mode

    def test_main_menu_mouse_hover_changes_selection(self):
        """Moving mouse over menu options changes selection."""
        with patch("rsp.systems.audio.SoundManager"):
            menu = MainMenu()

            initial_selection = menu.selected_option

            # Create mouse motion event over a different option
            event = Mock()
            event.position = Mock()
            event.position.x = 40
            event.position.y = 23  # Second option (21 + 2)

            menu.handle_mouse_motion(event)

            # Selection should change
            assert menu.selected_option != initial_selection

    def test_settings_menu_back_button_click(self):
        """Clicking Back button returns 'back' action."""
        with patch("rsp.systems.audio.SoundManager"):
            settings = GameSettings()
            menu = SettingsMenu(settings)

            # Find Back option (should be last)
            back_index = len(menu.options) - 1

            # Create click event on Back
            # Calculate correct Y position based on layout
            # Note: separators don't take up render space, so count non-separators
            layout = menu._get_menu_layout_params()
            menu_height = GameConfig.SCREEN_HEIGHT - 4  # Matches actual Settings menu height
            box_top = (GameConfig.SCREEN_HEIGHT - menu_height) // 2

            # Calculate render_index for Back (skipping separators)
            render_index = sum(
                1
                for i, opt in enumerate(menu.options)
                if i < back_index and opt.get("type") != "separator"
            )
            option_y = menu.option_row(render_index, box_top)

            event = Mock()
            event.button = tcod.event.MouseButton.LEFT  # Required for handle_mouse_click dispatch
            event.tile = Mock()
            event.tile.x = 40
            event.tile.y = option_y
            event.position = Mock()
            event.position.x = 40
            event.position.y = option_y

            # Select and click Back
            menu.handle_mouse_motion(event)
            result = menu.handle_mouse_click(event)

            assert result == "back"

    @pytest.mark.parametrize("graphics_mode", ["glyph", "graphics"])
    def test_volume_slider_visual_indicators(self, graphics_mode):
        """The master volume row shows both arrows and the current percent."""
        with patch("rsp.systems.audio.SoundManager"):
            console = tcod.console.Console(width=80, height=50, order="F")
            settings = GameSettings()
            settings.graphics_mode = graphics_mode
            settings.set_volume_percent("master", 35)
            menu = SettingsMenu(settings)

            menu.render(console)

            rows = ["".join(chr(c) for c in console.ch[:, y]) for y in range(console.height)]
            slider_rows = [r for r in rows if "35%" in r]
            assert slider_rows, "master volume percent not drawn"
            assert "\u25c0" in slider_rows[0] and "\u25b6" in slider_rows[0]


class TestMenuKeyboardInteractions:
    """Test menu keyboard interaction functionality."""

    def test_settings_menu_arrow_keys_adjust_volume(self):
        """Left/Right arrow keys adjust volume."""
        with patch("rsp.systems.audio.SoundManager"):
            settings = GameSettings()
            settings.set_volume_percent("master", 50)

            menu = SettingsMenu(settings)
            menu.selected_option = next(
                i for i, o in enumerate(menu.options) if o.get("key") == "master"
            )

            # Press right arrow
            event = tcod.event.KeyDown(
                scancode=0, sym=tcod.event.KeySym.RIGHT, mod=tcod.event.Modifier(0)
            )

            menu.handle_input(event)

            # Volume should increase
            assert settings.get_volume_percent("master") == 55

            # Press left arrow
            event.sym = tcod.event.KeySym.LEFT
            menu.handle_input(event)

            # Volume should decrease back
            assert settings.get_volume_percent("master") == 50

    def test_settings_menu_enter_toggles_option(self):
        """Pressing Enter on toggle options changes them."""
        with patch("rsp.systems.audio.SoundManager"):
            settings = GameSettings()
            initial_mode = settings.graphics_mode

            menu = SettingsMenu(settings)

            # Find and select graphics mode option
            for i, opt in enumerate(menu.options):
                if opt.get("key") == "graphics_mode":
                    menu.selected_option = i
                    break

            # Press Enter
            event = tcod.event.KeyDown(
                scancode=0, sym=tcod.event.KeySym.RETURN, mod=tcod.event.Modifier(0)
            )

            menu.handle_input(event)

            # Mode should toggle
            assert settings.graphics_mode != initial_mode


class TestMenuEdgeCases:
    """Test edge cases and error handling."""

    @pytest.mark.parametrize("selected_key", ["master", "graphics_mode"])
    @pytest.mark.parametrize("tile", [(0, 0), (79, 0), (40, 1), (0, 49), (79, 49), (-10, 200)])
    def test_click_outside_options_changes_nothing(self, tile, selected_key):
        """A click above, below or off the option list must not activate any option."""
        with patch("rsp.systems.audio.SoundManager"):
            settings = GameSettings()
            settings.set_volume_percent("master", 50)
            menu = SettingsMenu(settings)
            menu.selected_option = next(
                i for i, opt in enumerate(menu.options) if opt.get("key") == selected_key
            )
            before = (settings.get_volume_percent("master"), settings.graphics_mode)

            event = tcod.event.MouseButtonDown((0, 0), tile, tcod.event.MouseButton.LEFT)
            menu.handle_mouse_motion(event)
            result = menu.handle_mouse_click(event)

            assert result == ""
            assert (settings.get_volume_percent("master"), settings.graphics_mode) == before

    def test_menu_handles_missing_event_attributes(self):
        """Menu handles events with missing attributes gracefully."""
        with patch("rsp.systems.audio.SoundManager"):
            settings = GameSettings()
            menu = SettingsMenu(settings)

            # Create event without position
            event = Mock()
            event.position = None

            # Should return False, not crash
            result = menu.handle_mouse_motion(event)
            assert not result
