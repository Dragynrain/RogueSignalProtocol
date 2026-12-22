#!/usr/bin/env python3
"""
Menu navigation flow integration tests.

Tests menu system behavior including:
- Opening and closing menus
- Menu stack management (nested menus)
- Escape key handling
- Menu state isolation from gameplay

These tests verify players can reliably navigate menus
and that menus don't interfere with game state.
"""

import pytest
import tcod.event

from rsp.input.handler import InputHandler


class TestBasicMenuNavigation:
    """Test fundamental menu open/close operations."""

    def test_inventory_closes_with_escape(self, basic_game_engine):
        """Test inventory menu closes with Escape when open."""
        engine = basic_game_engine
        handler = InputHandler(engine, None)

        # Close any active dialogues (they have higher priority than menus)
        if engine.dialogue_state.is_active():
            engine.dialogue_state.close()

        # Manually set inventory open (simulating it being opened)
        engine.show_inventory = True

        # Close with Escape
        key_esc = tcod.event.KeyDown(
            scancode=0, sym=tcod.event.KeySym.ESCAPE, mod=tcod.event.Modifier.NONE, repeat=False
        )
        handler.handle_keydown(key_esc)

        assert not engine.show_inventory, "Inventory should close with Escape"

    def test_help_menu_closes_with_escape(self, basic_game_engine):
        """Test help menu closes with Escape when open."""
        engine = basic_game_engine
        handler = InputHandler(engine, None)

        # Close any active dialogues (they have higher priority than menus)
        if engine.dialogue_state.is_active():
            engine.dialogue_state.close()

        # Manually set help open
        engine.show_help = True

        # Close with Escape
        key_esc = tcod.event.KeyDown(
            scancode=0, sym=tcod.event.KeySym.ESCAPE, mod=tcod.event.Modifier.NONE, repeat=False
        )
        handler.handle_keydown(key_esc)

        assert not engine.show_help, "Help should close with Escape"

    def test_lore_viewer_closes_with_escape(self, basic_game_engine):
        """Test lore viewer closes with Escape when open."""
        engine = basic_game_engine
        handler = InputHandler(engine, None)

        # Close any active dialogues (they have higher priority than menus)
        if engine.dialogue_state.is_active():
            engine.dialogue_state.close()

        # Manually set lore viewer open
        engine.show_lore_viewer = True

        # Close with Escape
        key_esc = tcod.event.KeyDown(
            scancode=0, sym=tcod.event.KeySym.ESCAPE, mod=tcod.event.Modifier.NONE, repeat=False
        )
        handler.handle_keydown(key_esc)

        assert not engine.show_lore_viewer, "Lore viewer should close with Escape"


class TestMenuStackBehavior:
    """Test menu stack management (nested menus)."""

    def test_escape_closes_active_menu(self, basic_game_engine):
        """Test Escape closes whichever menu is currently active."""
        engine = basic_game_engine
        handler = InputHandler(engine, None)

        # Close any active dialogues (they have higher priority than menus)
        if engine.dialogue_state.is_active():
            engine.dialogue_state.close()

        # Open inventory
        engine.show_inventory = True

        # Escape closes it
        key_esc = tcod.event.KeyDown(
            scancode=0, sym=tcod.event.KeySym.ESCAPE, mod=tcod.event.Modifier.NONE, repeat=False
        )
        handler.handle_keydown(key_esc)
        assert not engine.show_inventory

        # Another Escape doesn't crash (no menus open) - verify no menus reopened
        handler.handle_keydown(key_esc)
        assert not engine.show_inventory


class TestMenuEscapeHandling:
    """Test Escape key behavior across different menu states."""

    def test_escape_from_gameplay_does_not_crash(self, basic_game_engine):
        """Test Escape during normal gameplay doesn't crash."""
        engine = basic_game_engine
        handler = InputHandler(engine, None)

        # No menus open
        assert not engine.show_inventory
        assert not engine.show_help
        assert not engine.show_lore_viewer

        # Press Escape
        key_esc = tcod.event.KeyDown(
            scancode=0, sym=tcod.event.KeySym.ESCAPE, mod=tcod.event.Modifier.NONE, repeat=False
        )
        handler.handle_keydown(key_esc)

        # Should not crash and menus should still be closed
        assert not engine.show_inventory
        assert not engine.show_help
        assert not engine.show_lore_viewer

    def test_multiple_escapes_close_all_menus(self, basic_game_engine):
        """Test multiple Escape presses close all menus."""
        engine = basic_game_engine
        engine.dialogue_state.close()  # the intro dialogue would swallow every key
        handler = InputHandler(engine, None)

        # Open inventory
        key_i = tcod.event.KeyDown(
            scancode=0, sym=tcod.event.KeySym.I, mod=tcod.event.Modifier.NONE, repeat=False
        )
        handler.handle_keydown(key_i)
        assert engine.show_inventory, "I should open the inventory"

        # Press Escape multiple times
        key_esc = tcod.event.KeyDown(
            scancode=0, sym=tcod.event.KeySym.ESCAPE, mod=tcod.event.Modifier.NONE, repeat=False
        )

        for _ in range(5):
            handler.handle_keydown(key_esc)

        # All menus should be closed
        assert not engine.show_inventory
        assert not engine.show_help
        assert not engine.show_lore_viewer


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
