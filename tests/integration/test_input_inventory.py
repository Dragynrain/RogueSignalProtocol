"""
Inventory Screen Input Testing

Navigation wraps over equipped exploits + inventory items, page keys move 5,
confirm unequips an equipped exploit, cancel/toggle close the screen.

Help, lore, graphics-preview and achievements menu input is tested in
test_input_help_lore.py and test_input_achievements.py; gamepad auto-repeat
in test_gamepad_auto_repeat.py.
"""

import pytest

from rsp.core.data import GameData
from rsp.input.actions import InputAction
from rsp.input.handler import InputHandler


@pytest.fixture
def inventory_engine():
    """Game engine with the inventory open and several selectable entries."""
    from tests.fixtures.standard_patterns import create_basic_game_environment

    engine = create_basic_game_environment()
    if engine.dialogue_state.is_active():
        engine.dialogue_state.close()

    manager = engine.player.inventory_manager
    manager.equipped_exploits = list(GameData.EXPLOITS)[: manager.max_equipped_exploits]
    engine.show_inventory = True
    engine.inventory_selection = 0
    return engine


def _total(engine):
    manager = engine.player.inventory_manager
    return len(manager.equipped_exploits) + len(manager.get_display_items())


def _press(engine, action):
    InputHandler(engine, renderer=None)._execute_action(action)


class TestInventoryNavigation:
    def test_fixture_has_enough_entries(self, inventory_engine):
        assert _total(inventory_engine) >= 3

    @pytest.mark.parametrize("action", [InputAction.NAVIGATE_DOWN, InputAction.MOVE_SOUTH])
    def test_down_moves_one(self, inventory_engine, action):
        _press(inventory_engine, action)
        assert inventory_engine.inventory_selection == 1

    @pytest.mark.parametrize("action", [InputAction.NAVIGATE_UP, InputAction.MOVE_NORTH])
    def test_up_moves_one(self, inventory_engine, action):
        inventory_engine.inventory_selection = 2
        _press(inventory_engine, action)
        assert inventory_engine.inventory_selection == 1

    def test_down_from_last_wraps_to_first(self, inventory_engine):
        inventory_engine.inventory_selection = _total(inventory_engine) - 1
        _press(inventory_engine, InputAction.NAVIGATE_DOWN)
        assert inventory_engine.inventory_selection == 0

    def test_up_from_first_wraps_to_last(self, inventory_engine):
        _press(inventory_engine, InputAction.NAVIGATE_UP)
        assert inventory_engine.inventory_selection == _total(inventory_engine) - 1

    def test_page_down_moves_five_with_wrap(self, inventory_engine):
        _press(inventory_engine, InputAction.NAVIGATE_PAGE_DOWN)
        assert inventory_engine.inventory_selection == 5 % _total(inventory_engine)

    def test_page_up_moves_five_with_wrap(self, inventory_engine):
        _press(inventory_engine, InputAction.NAVIGATE_PAGE_UP)
        assert inventory_engine.inventory_selection == -5 % _total(inventory_engine)

    def test_empty_inventory_navigation_stays_at_zero(self, inventory_engine):
        inventory_engine.player.inventory_manager.equipped_exploits.clear()
        inventory_engine.player.inventory_manager.items.clear()

        _press(inventory_engine, InputAction.NAVIGATE_DOWN)
        _press(inventory_engine, InputAction.NAVIGATE_UP)

        assert inventory_engine.inventory_selection == 0


class TestInventoryActions:
    def test_confirm_on_equipped_exploit_unequips_it(self, inventory_engine):
        manager = inventory_engine.player.inventory_manager
        inventory_engine.inventory_selection = 1
        selected = manager.equipped_exploits[1]

        _press(inventory_engine, InputAction.CONFIRM)

        assert selected not in manager.equipped_exploits
        assert inventory_engine.show_inventory is True

    def test_empty_inventory_confirm_keeps_screen_open(self, inventory_engine):
        inventory_engine.player.inventory_manager.equipped_exploits.clear()
        inventory_engine.player.inventory_manager.items.clear()

        _press(inventory_engine, InputAction.CONFIRM)

        assert inventory_engine.show_inventory is True

    @pytest.mark.parametrize("action", [InputAction.CANCEL, InputAction.TOGGLE_INVENTORY])
    def test_cancel_and_toggle_close(self, inventory_engine, action):
        _press(inventory_engine, action)
        assert inventory_engine.show_inventory is False


class TestMainMenuNavigation:
    def test_down_moves_selection(self):
        from rsp.ui.menu_main import MainMenu

        menu = MainMenu()
        start = menu.selected_option
        menu.execute_action(InputAction.NAVIGATE_DOWN)
        assert menu.selected_option == start + 1

    def test_up_moves_selection(self):
        from rsp.ui.menu_main import MainMenu

        menu = MainMenu()
        menu.selected_option = 1
        menu.execute_action(InputAction.NAVIGATE_UP)
        assert menu.selected_option == 0
