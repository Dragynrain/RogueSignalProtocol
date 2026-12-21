"""
Look mode, targeting mode and inventory input.

Covers:
- Look and targeting cursor movement, exact per direction, by action and by real key event
- Cursor clamping at map edges
- Targeting entered the real way (exploit slot key), exploit firing on CONFIRM, range check
- Cancel paths, including the game-loop ESC regressions
- Inventory navigation with a known number of items
"""

import pytest
import tcod.event

from rsp.combat.inventory import ExploitItem
from rsp.core.data import GameData
from rsp.entities.base import Position
from rsp.input.actions import InputAction
from tests.fixtures.quick_fixtures import positioned_enemy
from tests.fixtures.standard_patterns import create_basic_game_environment

DIRECTIONS = [
    (InputAction.MOVE_NORTH, 0, -1),
    (InputAction.MOVE_SOUTH, 0, 1),
    (InputAction.MOVE_EAST, 1, 0),
    (InputAction.MOVE_WEST, -1, 0),
    (InputAction.MOVE_NORTHEAST, 1, -1),
    (InputAction.MOVE_NORTHWEST, -1, -1),
    (InputAction.MOVE_SOUTHEAST, 1, 1),
    (InputAction.MOVE_SOUTHWEST, -1, 1),
    (InputAction.NAVIGATE_UP, 0, -1),
    (InputAction.NAVIGATE_DOWN, 0, 1),
    (InputAction.NAVIGATE_LEFT, -1, 0),
    (InputAction.NAVIGATE_RIGHT, 1, 0),
]

# Default keyboard bindings (default_bindings.json) for the 8 directions
KEY_DIRECTIONS = [
    (tcod.event.KeySym.W, 0, -1),
    (tcod.event.KeySym.S, 0, 1),
    (tcod.event.KeySym.D, 1, 0),
    (tcod.event.KeySym.A, -1, 0),
    (tcod.event.KeySym.E, 1, -1),
    (tcod.event.KeySym.Q, -1, -1),
    (tcod.event.KeySym.C, 1, 1),
    (tcod.event.KeySym.Z, -1, 1),
    (tcod.event.KeySym.UP, 0, -1),
    (tcod.event.KeySym.KP_3, 1, 1),
]


def key(sym):
    return tcod.event.KeyDown(scancode=0, sym=sym, mod=tcod.event.Modifier.NONE)


@pytest.fixture
def engine():
    eng = create_basic_game_environment()
    if eng.dialogue_state.is_active():
        eng.dialogue_state.close()
    return eng


@pytest.fixture
def look_engine(engine):
    engine.input_handler._execute_action(InputAction.TOGGLE_LOOK_MODE)
    assert engine.look_mode is True
    assert engine.look_cursor_position == engine.player.position
    return engine


@pytest.fixture
def targeting_engine(engine):
    """Enter targeting the real way: equip Code Injection and press its slot."""
    inv = engine.player.inventory_manager
    inv.equipped_exploits.clear()
    item = ExploitItem("code_injection", GameData.EXPLOITS["code_injection"])
    inv.add_item(item)
    inv.equip_exploit(item)
    engine.player.heat = 0
    engine.input_handler._execute_action(InputAction.EXPLOIT_SLOT_1)
    assert engine.targeting_mode is True
    assert engine.targeting_exploit == "code_injection"
    return engine


class TestLookModeCursor:
    @pytest.mark.parametrize("action,dx,dy", DIRECTIONS, ids=lambda v: getattr(v, "name", v))
    def test_action_moves_cursor_exactly(self, look_engine, action, dx, dy):
        start = look_engine.look_cursor_position
        turn = look_engine.turn

        look_engine.input_handler._execute_action(action)

        assert look_engine.look_cursor_position == Position(start.x + dx, start.y + dy)
        assert look_engine.turn == turn
        assert look_engine.player.position == start

    @pytest.mark.parametrize("sym,dx,dy", KEY_DIRECTIONS, ids=lambda v: getattr(v, "name", v))
    def test_key_moves_cursor_exactly(self, look_engine, sym, dx, dy):
        start = look_engine.look_cursor_position

        look_engine.input_handler.handle_keydown(key(sym))

        assert look_engine.look_cursor_position == Position(start.x + dx, start.y + dy)

    def test_cursor_clamps_at_top_left_corner(self, look_engine):
        for _ in range(100):
            look_engine.input_handler._execute_action(InputAction.MOVE_NORTHWEST)

        assert look_engine.look_cursor_position == Position(0, 0)

    def test_cursor_clamps_at_bottom_right_corner(self, look_engine):
        from rsp.core.config import GameConfig

        for _ in range(100):
            look_engine.input_handler._execute_action(InputAction.MOVE_SOUTHEAST)

        assert look_engine.look_cursor_position == Position(
            GameConfig.MAP_WIDTH - 1, GameConfig.MAP_HEIGHT - 1
        )

    def test_confirm_keeps_look_mode_and_cursor(self, look_engine):
        start = look_engine.look_cursor_position

        look_engine.input_handler._execute_action(InputAction.CONFIRM)

        assert look_engine.look_mode is True
        assert look_engine.look_cursor_position == start

    @pytest.mark.parametrize("action", [InputAction.CANCEL, InputAction.TOGGLE_LOOK_MODE])
    def test_cancel_and_toggle_exit_look_mode(self, look_engine, action):
        look_engine.input_handler._execute_action(action)

        assert look_engine.look_mode is False

    def test_toggle_inventory_is_swallowed(self, look_engine):
        look_engine.input_handler._execute_action(InputAction.TOGGLE_INVENTORY)

        assert look_engine.look_mode is True
        assert look_engine.show_inventory is False


class TestTargetingCursor:
    @pytest.mark.parametrize("action,dx,dy", DIRECTIONS, ids=lambda v: getattr(v, "name", v))
    def test_action_moves_cursor_exactly(self, targeting_engine, action, dx, dy):
        start = targeting_engine.cursor_position

        targeting_engine.input_handler._execute_action(action)

        assert targeting_engine.cursor_position == Position(start.x + dx, start.y + dy)
        assert targeting_engine.player.position == start

    @pytest.mark.parametrize("sym,dx,dy", KEY_DIRECTIONS, ids=lambda v: getattr(v, "name", v))
    def test_key_moves_cursor_exactly(self, targeting_engine, sym, dx, dy):
        start = targeting_engine.cursor_position

        targeting_engine.input_handler.handle_keydown(key(sym))

        assert targeting_engine.cursor_position == Position(start.x + dx, start.y + dy)

    def test_cursor_clamps_at_top_edge(self, targeting_engine):
        x = targeting_engine.cursor_position.x
        for _ in range(100):
            targeting_engine.input_handler._execute_action(InputAction.MOVE_NORTH)

        assert targeting_engine.cursor_position == Position(x, 0)

    @pytest.mark.parametrize(
        "action",
        [InputAction.TOGGLE_INVENTORY, InputAction.TOGGLE_HELP, InputAction.TOGGLE_LORE_VIEWER],
    )
    def test_ui_toggles_blocked(self, targeting_engine, action):
        targeting_engine.input_handler._execute_action(action)

        assert targeting_engine.targeting_mode is True
        assert targeting_engine.show_inventory is False
        assert targeting_engine.show_help is False
        assert targeting_engine.show_lore_viewer is False

    def test_unrelated_action_is_consumed_without_a_turn(self, targeting_engine):
        turn = targeting_engine.turn
        pos = targeting_engine.player.position

        assert targeting_engine.input_handler._execute_action(InputAction.WAIT) is True

        assert targeting_engine.turn == turn
        assert targeting_engine.player.position == pos
        assert targeting_engine.targeting_mode is True


class TestTargetingConfirm:
    def _place_enemy(self, engine, dx, dy):
        engine.enemies.clear()
        pos = Position(engine.player.x + dx, engine.player.y + dy)
        engine.game_map.walls.discard((pos.x, pos.y))
        enemy = positioned_enemy("scanner", pos.x, pos.y)
        engine.enemies.append(enemy)
        return enemy

    def test_confirm_on_enemy_in_range_fires_exploit(self, targeting_engine):
        engine = targeting_engine
        enemy = self._place_enemy(engine, 2, 0)
        hp_before = enemy.cpu

        engine.input_handler.handle_keydown(key(tcod.event.KeySym.D))
        engine.input_handler.handle_keydown(key(tcod.event.KeySym.D))
        assert engine.cursor_position == enemy.position
        engine.input_handler._execute_action(InputAction.CONFIRM)

        assert enemy.cpu < hp_before or enemy not in engine.enemies
        assert engine.player.heat > 0
        assert engine.targeting_mode is False

    def test_confirm_out_of_range_does_not_fire(self, targeting_engine):
        engine = targeting_engine
        enemy = self._place_enemy(engine, 6, 0)  # Code Injection range is 5
        hp_before = enemy.cpu
        engine.cursor_position = enemy.position

        engine.input_handler._execute_action(InputAction.CONFIRM)

        assert enemy.cpu == hp_before
        assert engine.player.heat == 0
        assert any("Out of range" in str(m) for m in engine.message_log.messages[-3:])

    def test_confirm_with_no_exploit_selected_exits_targeting(self, engine):
        engine.targeting_mode = True
        engine.targeting_exploit = None

        engine.input_handler._execute_action(InputAction.CONFIRM)

        assert engine.targeting_mode is False


class TestTargetingCancel:
    def test_cancel_exits_targeting_and_clears_exploit(self, targeting_engine):
        targeting_engine.input_handler._execute_action(InputAction.CANCEL)

        assert targeting_engine.targeting_mode is False
        assert targeting_engine.targeting_exploit is None

    def test_cancel_preserves_exploit(self, targeting_engine):
        equipped_before = list(targeting_engine.player.inventory_manager.equipped_exploits)

        targeting_engine.input_handler._execute_action(InputAction.CANCEL)

        assert targeting_engine.player.inventory_manager.equipped_exploits == equipped_before
        assert targeting_engine.player.heat == 0

    def test_escape_key_via_game_loop_cancels_targeting(self, targeting_engine):
        """Regression: ESC during targeting cancels targeting and does not go to the menu."""
        from rsp.core.loop import handle_game_input_events

        engine = targeting_engine
        should_continue, result_game = handle_game_input_events(
            key(tcod.event.KeySym.ESCAPE), engine, engine.input_handler
        )

        assert should_continue is True
        assert result_game is engine
        assert engine.targeting_mode is False

    def test_escape_key_repeat_doesnt_go_to_menu(self, targeting_engine):
        """Regression: key repeat sends several ESC events; none of them may go to the menu."""
        from rsp.core.loop import handle_game_input_events

        engine = targeting_engine
        for i in range(3):
            should_continue, result_game = handle_game_input_events(
                key(tcod.event.KeySym.ESCAPE), engine, engine.input_handler
            )
            assert should_continue is True, f"ESC #{i+1} should continue"
            assert result_game is engine, f"ESC #{i+1} should not go to menu"

        assert engine.targeting_mode is False


class TestInventoryNavigation:
    @pytest.fixture
    def inventory_engine(self, engine):
        """Inventory open with at least 7 entries."""
        inv = engine.player.inventory_manager
        inv.equipped_exploits.clear()
        inv.items.clear()
        for k in ("code_injection", "buffer_overflow"):
            item = ExploitItem(k, GameData.EXPLOITS[k])
            inv.add_item(item)
            inv.equip_exploit(item)
        for k in ("system_hop", "decoy_swarm", "logic_bomb", "threat_scan", "log_wiper"):
            inv.add_item(ExploitItem(k, GameData.EXPLOITS[k]))
        engine.show_inventory = True
        engine.inventory_selection = 0
        return engine

    def _total(self, engine):
        inv = engine.player.inventory_manager
        return len(inv.equipped_exploits) + len(inv.get_display_items())

    def test_fixture_has_several_entries(self, inventory_engine):
        assert self._total(inventory_engine) >= 7

    def test_navigate_down_moves_one(self, inventory_engine):
        inventory_engine.input_handler._execute_action(InputAction.NAVIGATE_DOWN)

        assert inventory_engine.inventory_selection == 1

    def test_navigate_up_moves_one(self, inventory_engine):
        inventory_engine.inventory_selection = 2

        inventory_engine.input_handler._execute_action(InputAction.NAVIGATE_UP)

        assert inventory_engine.inventory_selection == 1

    def test_navigate_down_wraps_from_last(self, inventory_engine):
        inventory_engine.inventory_selection = self._total(inventory_engine) - 1

        inventory_engine.input_handler._execute_action(InputAction.NAVIGATE_DOWN)

        assert inventory_engine.inventory_selection == 0

    def test_page_down_then_up(self, inventory_engine):
        handler = inventory_engine.input_handler
        total = self._total(inventory_engine)

        handler._execute_action(InputAction.NAVIGATE_PAGE_DOWN)
        after_down = inventory_engine.inventory_selection
        handler._execute_action(InputAction.NAVIGATE_PAGE_UP)

        assert after_down == 5 % total
        assert inventory_engine.inventory_selection == 0

    def test_escape_closes_inventory(self, inventory_engine):
        inventory_engine.input_handler._execute_action(InputAction.CANCEL)

        assert inventory_engine.show_inventory is False

    def test_toggle_inventory_closes_inventory(self, inventory_engine):
        inventory_engine.input_handler._execute_action(InputAction.TOGGLE_INVENTORY)

        assert inventory_engine.show_inventory is False

    def test_confirm_on_equipped_exploit_unequips_it(self, inventory_engine):
        inv = inventory_engine.player.inventory_manager
        first = inv.equipped_exploits[0]
        inventory_engine.inventory_selection = 0

        inventory_engine.input_handler._execute_action(InputAction.CONFIRM)

        assert first not in inv.equipped_exploits

    def test_confirm_on_inventory_exploit_equips_it(self, inventory_engine):
        inv = inventory_engine.player.inventory_manager
        display = inv.get_display_items()
        index = next(
            i for i, item in enumerate(display) if item.exploit_key not in inv.equipped_exploits
        )
        key_to_equip = display[index].exploit_key
        inventory_engine.inventory_selection = len(inv.equipped_exploits) + index

        inventory_engine.input_handler._execute_action(InputAction.CONFIRM)

        assert key_to_equip in inv.equipped_exploits

    def test_empty_inventory_navigation_stays_at_zero(self, inventory_engine):
        inventory_engine.player.inventory_manager.equipped_exploits.clear()
        inventory_engine.player.inventory_manager.items.clear()

        inventory_engine.input_handler._execute_action(InputAction.NAVIGATE_DOWN)

        assert inventory_engine.inventory_selection == 0
