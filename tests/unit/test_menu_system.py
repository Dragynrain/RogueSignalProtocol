#!/usr/bin/env python3
"""
Comprehensive Menu System Tests

Tests all menu functionality including:
- MainMenu (initialization, navigation, selection, warnings)
- HelpMenu and LoreMenu
- MenuBackground (graphics mode handling)
- SettingsMenu
- Menu navigation logic and state management
- Menu integration and error handling

Consolidated from test_menus.py and test_menu_system.py
"""

from unittest.mock import Mock, patch

import pytest
import tcod
import tcod.event

from rsp.core.config import GameSettings
from rsp.systems.save import SaveGameManager
from rsp.ui.menu_about import AboutMenu
from rsp.ui.menu_help_lore import HelpMenu, LoreMenu
from rsp.ui.menus import MainMenu, MenuBackground


class TestMainMenu:
    """Test the MainMenu class functionality."""

    def test_main_menu_initialization_with_save_exists(self):
        """MainMenu initializes correctly when save file exists."""
        # Clear singleton to ensure test isolation (prevents state bleed from parallel tests)
        GameSettings._instance = None
        with patch.object(SaveGameManager, "save_exists", return_value=True):
            # Create settings FIRST so both menus see the same ascension state
            settings = GameSettings()  # Loads from user_settings.json
            settings.graphics_mode = "glyphs"  # Start in glyph mode

            # Without graphics mode, Graphics Preview is hidden
            # Note: Ascension option only appears when highest_unlocked > 0
            menu = MainMenu()
            assert menu.selected_option == 0
            assert any(opt.startswith("Continue") for opt in menu.options)
            assert "New Game" in menu.options
            assert "Tutorial" in menu.options
            assert "Graphics Preview" not in menu.options  # Hidden in glyph mode
            # Base: Continue, New, Tutorial, Settings, Controls, Help, Achievements, Data Fragments, About, Exit (10)
            # Plus Ascension if unlocked (settings loaded from user_settings.json)
            base_count = 10
            if settings.get_highest_ascension_unlocked() > 0:
                base_count += 1  # Ascension option added
            assert len(menu.options) == base_count
            assert menu.show_warning is False

            # With graphics mode settings, Graphics Preview is shown (if graphics_preview_menu exists)
            settings.graphics_mode = "graphics"
            mock_menus = {
                "graphics_preview_menu": Mock()
            }  # Mock menus dict with graphics_preview_menu
            menu_graphics = MainMenu(menus=mock_menus)
            assert "Graphics Preview" in menu_graphics.options
            # Graphics Preview should be the only difference from base menu
            # (both menus have same Continue/Ascension state from same save_exists mock)
            assert len(menu_graphics.options) == len(menu.options) + 1

    def test_main_menu_initialization_no_save(self):
        """MainMenu initializes correctly when no save file exists."""
        with patch.object(SaveGameManager, "save_exists", return_value=False):
            # Without settings (glyph mode), Graphics Preview is hidden
            # Note: Ascension option only appears when highest_unlocked > 0
            settings = GameSettings()  # Registers as singleton
            menu = MainMenu()
            assert menu.selected_option == 0
            assert not any(opt.startswith("Continue") for opt in menu.options)
            assert "New Game" in menu.options
            assert "Tutorial" in menu.options
            assert "Graphics Preview" not in menu.options  # Hidden in glyph mode
            # Base: New, Tutorial, Settings, Controls, Help, Achievements, Data Fragments, About, Exit (9)
            # Plus Ascension if unlocked
            base_count = 9
            if settings.get_highest_ascension_unlocked() > 0:
                base_count += 1  # Ascension option added
            assert len(menu.options) == base_count
            assert isinstance(menu.options, list)
            assert menu.show_warning is False

            # With graphics mode settings, Graphics Preview is shown (if graphics_preview_menu exists)
            settings.graphics_mode = "graphics"
            mock_menus = {
                "graphics_preview_menu": Mock()
            }  # Mock menus dict with graphics_preview_menu
            menu_graphics = MainMenu(menus=mock_menus)
            assert "Graphics Preview" in menu_graphics.options
            # Graphics Preview should be the only difference from base menu
            assert len(menu_graphics.options) == len(menu.options) + 1

    def test_refresh_options_with_continue(self):
        """refresh_options() correctly adds continue option when save exists."""
        with patch.object(SaveGameManager, "save_exists", return_value=True):
            menu = MainMenu()
            menu.refresh_options(show_continue=True)
            assert any(opt.startswith("Continue") for opt in menu.options)
            # mid_game_mode is False when no active_game provided
            assert menu.mid_game_mode is False

    def test_refresh_options_without_continue(self):
        """refresh_options() correctly removes continue option for mid-game."""
        with patch.object(SaveGameManager, "save_exists", return_value=True):
            menu = MainMenu()
            menu.refresh_options(show_continue=False)
            assert not any(opt.startswith("Continue") for opt in menu.options)
            # mid_game_mode is False when no active_game provided
            # (changed: mid_game_mode now depends on active_game, not show_continue)
            assert menu.mid_game_mode is False

    def test_refresh_options_with_active_game(self):
        """refresh_options() sets mid_game_mode when active_game provided."""
        # Create mock game with alive player
        mock_game = Mock()
        mock_game.player = Mock()
        mock_game.player.cpu = 100
        mock_game.game_over = False

        with patch.object(SaveGameManager, "save_exists", return_value=True):
            menu = MainMenu()
            menu.refresh_options(show_continue=True, active_game=mock_game)
            # Should show Continue and enable START button toggle
            assert any(opt.startswith("Continue") for opt in menu.options)
            assert menu.mid_game_mode is True  # Can resume with START button

    def test_menu_selection_enter_new_game(self):
        """Selecting New Game returns correct action."""
        with patch.object(SaveGameManager, "save_exists", return_value=False):
            menu = MainMenu()
            # Select "New Game" option (should be index 0 when no save exists)
            menu.selected_option = 0

            # Create mock keyboard event for ENTER key
            enter_event = tcod.event.KeyDown(
                scancode=0, sym=tcod.event.KeySym.RETURN, mod=tcod.event.Modifier.NONE
            )

            result = menu.handle_input(enter_event)

            assert result == "new_game"

    def test_menu_warning_system(self):
        """Menu warning system works when trying to overwrite save."""
        with patch.object(SaveGameManager, "save_exists", return_value=True):
            menu = MainMenu()
            # Select "New Game" when save exists - should show warning
            new_game_index = menu.options.index("New Game")
            menu.selected_option = new_game_index

            enter_event = tcod.event.KeyDown(
                scancode=0, sym=tcod.event.KeySym.RETURN, mod=tcod.event.Modifier.NONE
            )

            result = menu.handle_input(enter_event)

            # Should show warning instead of starting new game
            assert menu.show_warning is True

    def test_menu_warning_shows_in_mid_game_mode(self):
        """Warning should appear when New Game selected in mid-game mode with save file.

        Bug fix: Previously, mid_game_mode bypassed the warning check, allowing
        players to accidentally start a new game without confirmation when returning
        to main menu from an active game.
        """
        with patch.object(SaveGameManager, "save_exists", return_value=True):
            # Create mock active game
            mock_game = Mock()
            mock_game.player = Mock()
            mock_game.player.cpu = 100
            mock_game.game_over = False

            menu = MainMenu()
            # Set up mid-game mode (simulating returning to menu from active game)
            menu.refresh_options(show_continue=True, active_game=mock_game)
            assert menu.mid_game_mode is True  # Verify we're in mid-game mode

            # Select "New Game" option
            new_game_index = menu.options.index("New Game")
            menu.selected_option = new_game_index

            enter_event = tcod.event.KeyDown(
                scancode=0, sym=tcod.event.KeySym.RETURN, mod=tcod.event.Modifier.NONE
            )

            result = menu.handle_input(enter_event)

            # Should show warning even in mid-game mode (save file exists!)
            assert menu.show_warning is True
            assert result == ""  # No action yet, waiting for confirmation

    def test_background_trace(self):
        """Menu correctly detects if background is available."""
        # Test without background
        menu = MainMenu()
        has_bg = menu._has_background()
        # Should be falsy (False, None, or empty)
        assert not has_bg

        # Test with mock background
        mock_background = Mock()
        mock_background.should_load_background.return_value = True
        mock_background.background_texture = Mock()  # Not None

        menu_with_bg = MainMenu(background=mock_background)
        result = menu_with_bg._has_background()
        # Should be truthy (the actual texture object or True)
        assert result


class TestMenuBackground:
    """Test menu background behavior for graphics mode."""

    def setup_method(self):
        """Set up menu background tests."""
        self.mock_context = Mock()
        self.mock_context.sdl_renderer = Mock()
        self.mock_settings = Mock(spec=GameSettings)
        self.mock_settings.graphics_mode = "graphics"

        self.menu_background = MenuBackground(self.mock_context, self.mock_settings)

    def test_should_load_background_graphics_mode(self):
        """Should load background in graphics mode."""
        self.mock_settings.graphics_mode = "graphics"
        self.menu_background.enabled = True
        self.mock_context.sdl_renderer = Mock()

        result = self.menu_background.should_load_background()
        assert result is True

    def test_should_not_load_background_ascii_mode(self):
        """Should not load background in glyph mode."""
        self.mock_settings.graphics_mode = "glyph"

        result = self.menu_background.should_load_background()
        assert result is False

    def test_should_not_load_background_when_disabled(self):
        """Should not load background when disabled."""
        self.mock_settings.graphics_mode = "graphics"
        self.menu_background.enabled = False

        result = self.menu_background.should_load_background()
        assert result is False

    def test_error_handling_disables_background(self):
        """Background handles errors by disabling."""
        self.menu_background._handle_background_error("test error", Exception("Test error"))

        assert self.menu_background.enabled is False

    def test_reset_background_system(self):
        """Background system can be reset after errors."""
        self.menu_background.enabled = False
        self.menu_background.reset_background_system()

        assert self.menu_background.enabled is True


class TestLoreMenu:
    """Test the LoreMenu class functionality."""

    def test_lore_menu_story_fragment_loading(self):
        """LoreMenu can load story fragments."""
        lore_menu = LoreMenu()
        # Initially story fragment manager should be None
        assert lore_menu.story_fragment_manager is None

        # Load story fragments should initialize the manager
        lore_menu._load_story_fragments()
        assert lore_menu.story_fragment_manager is not None


class TestAboutMenu:
    """Test the AboutMenu class functionality."""

    def test_about_menu_initialization(self):
        """AboutMenu initializes correctly."""
        about_menu = AboutMenu()
        assert about_menu is not None
        assert about_menu.selected_option == 0
        # Should have 4 items: Itch.io, Discord, GitHub, Back
        assert len(about_menu.links) == 4
        assert len(about_menu.options) == 4

    def test_about_menu_has_correct_urls(self):
        """AboutMenu contains correct URLs (no hallucination check)."""
        about_menu = AboutMenu()

        # Verify all URLs are exactly as expected
        assert about_menu.links[0]["url"] == "https://dragynrain.itch.io/rogue-signal-protocol"
        assert about_menu.links[1]["url"] == "https://discord.gg/5fykUtECqz"
        assert about_menu.links[2]["url"] == "https://github.com/Dragynrain/RogueSignalProtocol"
        assert about_menu.links[3]["url"] is None  # Back button has no URL

    def test_about_menu_back_action(self):
        """AboutMenu back option returns to main menu."""
        about_menu = AboutMenu()

        # Select last option (Back)
        about_menu.selected_option = len(about_menu.links) - 1

        # Press enter
        enter_event = tcod.event.KeyDown(
            scancode=0, sym=tcod.event.KeySym.RETURN, mod=tcod.event.Modifier.NONE
        )
        result = about_menu.handle_input(enter_event)

        assert result == "back"


class TestMenuIntegration:
    """Test menu system integration and transitions."""

    @pytest.mark.parametrize(
        "menu_factory,expected",
        [
            (MainMenu, ""),  # ESC on the main menu is disabled (no accidental exit)
            (HelpMenu, "back"),
            (AboutMenu, "back"),
        ],
    )
    def test_menu_escape_handling(self, menu_factory, expected):
        """ESC returns each menu's documented result."""
        escape_event = tcod.event.KeyDown(
            scancode=0, sym=tcod.event.KeySym.ESCAPE, mod=tcod.event.Modifier.NONE
        )
        assert menu_factory().handle_input(escape_event) == expected


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
