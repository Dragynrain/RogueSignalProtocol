#!/usr/bin/env python3
"""
Integration tests for Look Mode: real key events through the engine's InputHandler,
and EntityInspector results for entities placed at known positions.
"""

import pytest
import tcod.event

from rsp.combat.inventory import CodeHack, ExploitItem
from rsp.core.config import GameConfig, GameSettings
from rsp.core.data import GameData
from rsp.core.engine import GameEngine
from rsp.entities.base import Position
from rsp.level.map import RestoreNode
from rsp.systems.audio import NullSoundManager
from rsp.utils.inspection import EntityInspector
from tests.fixtures.quick_fixtures import positioned_enemy


def key(sym):
    return tcod.event.KeyDown(scancode=0, sym=sym, mod=tcod.event.Modifier.NONE, repeat=False)


def make_game():
    settings = GameSettings()
    return GameEngine(load_save=False, settings=settings, sound_manager=NullSoundManager(settings))


@pytest.fixture
def game():
    """A new game with the intro dialogue dismissed."""
    g = make_game()
    if g.dialogue_state.is_active():
        g.dialogue_state.close()
    return g


@pytest.fixture
def look_game(game):
    game.look_mode = True
    game.look_cursor_position = Position(game.player.x, game.player.y)
    return game


class TestLookModeKeys:
    def test_enter_look_mode_with_l_key(self, game):
        assert not game.look_mode

        game.input_handler.handle_keydown(key(tcod.event.KeySym.L))

        assert game.look_mode
        assert game.look_cursor_position == Position(game.player.x, game.player.y)

    def test_exit_look_mode_with_esc(self, look_game):
        look_game.input_handler.handle_keydown(key(tcod.event.KeySym.ESCAPE))

        assert not look_game.look_mode

    def test_exit_look_mode_with_l_key(self, look_game):
        look_game.input_handler.handle_keydown(key(tcod.event.KeySym.L))

        assert not look_game.look_mode

    def test_move_cursor_with_arrow_keys(self, look_game):
        x, y = look_game.player.x, look_game.player.y

        look_game.input_handler.handle_keydown(key(tcod.event.KeySym.RIGHT))
        assert look_game.look_cursor_position == Position(x + 1, y)

        look_game.input_handler.handle_keydown(key(tcod.event.KeySym.DOWN))
        assert look_game.look_cursor_position == Position(x + 1, y + 1)

    def test_move_cursor_with_numpad_keys(self, look_game):
        x, y = look_game.player.x, look_game.player.y

        look_game.input_handler.handle_keydown(key(tcod.event.KeySym.KP_6))

        assert look_game.look_cursor_position == Position(x + 1, y)

    def test_cursor_bounds_checking(self, look_game):
        look_game.look_cursor_position = Position(0, 0)
        look_game.input_handler.handle_keydown(key(tcod.event.KeySym.LEFT))
        look_game.input_handler.handle_keydown(key(tcod.event.KeySym.UP))
        assert look_game.look_cursor_position == Position(0, 0)

        far = Position(GameConfig.MAP_WIDTH - 1, GameConfig.MAP_HEIGHT - 1)
        look_game.look_cursor_position = far
        look_game.input_handler.handle_keydown(key(tcod.event.KeySym.RIGHT))
        look_game.input_handler.handle_keydown(key(tcod.event.KeySym.DOWN))
        assert look_game.look_cursor_position == far

        # Sanity check: the keys do move the cursor away from an edge
        look_game.input_handler.handle_keydown(key(tcod.event.KeySym.LEFT))
        assert look_game.look_cursor_position == Position(far.x - 1, far.y)


class TestEntityInspection:
    """Each entity is placed on a known cleared tile, so every assertion always runs."""

    def _spot(self, game, dx=3, dy=0):
        pos = Position(game.player.x + dx, game.player.y + dy)
        if not pos.is_valid(game.game_map.width, game.game_map.height):
            pos = Position(game.player.x - dx, game.player.y - dy)
        t = (pos.x, pos.y)
        game.game_map.walls.discard(t)
        game.enemies[:] = [e for e in game.enemies if (e.x, e.y) != t]
        for store in (
            game.game_map.code_hacks,
            game.game_map.exploit_pickups,
            game.game_map.cooling_nodes,
            game.game_map.story_fragments,
        ):
            store.pop(t, None)
        if game.game_map.gateway == pos:
            game.game_map.gateway = None
        return pos

    def test_inspect_player(self, game):
        info = EntityInspector.get_entity_at_position(game, Position(game.player.x, game.player.y))

        assert info["entity_type"] == "player"
        assert "Player" in info["name"]
        assert "CPU:" in info["details"]
        assert "Heat:" in info["details"]

    def test_inspect_enemy(self, game):
        pos = self._spot(game)
        enemy = positioned_enemy("scanner", pos.x, pos.y)
        game.enemies.append(enemy)
        game.player.can_see_enemy = lambda e, m: True  # only enemies on the map show

        info = EntityInspector.get_entity_at_position(game, pos)

        assert info["entity_type"] == "enemy"
        assert info["name"] != ""
        assert "State:" in info["details"]
        assert "CPU:" in info["details"]

    def test_inspect_wall(self, game):
        pos = self._spot(game)
        game.game_map.walls.add((pos.x, pos.y))

        info = EntityInspector.get_entity_at_position(game, pos)

        assert info["entity_type"] == "wall"
        assert "Barrier" in info["name"] or "Security" in info["name"]

    def test_inspect_floor(self, game):
        pos = self._spot(game)

        info = EntityInspector.get_entity_at_position(game, pos)

        assert info["entity_type"] in ["floor", "blind_spot"]
        assert info["name"] != ""

    def test_inspect_code_hack(self, game):
        pos = self._spot(game)
        game.game_map.code_hacks[(pos.x, pos.y)] = CodeHack(
            "crimson", "restore_cpu", "Crimson Code", "Restores CPU", quantity=1
        )

        info = EntityInspector.get_entity_at_position(game, pos)

        assert info["entity_type"] == "code_hack"
        assert "Code" in info["name"] or "Data" in info["name"]

    def test_inspect_exploit_pickup(self, game):
        pos = self._spot(game)
        game.game_map.exploit_pickups[(pos.x, pos.y)] = ExploitItem(
            "code_injection", GameData.EXPLOITS["code_injection"]
        )

        info = EntityInspector.get_entity_at_position(game, pos)

        assert info["entity_type"] == "exploit_pickup"
        assert info["name"] != ""
        assert "RAM:" in info["details"] or "Heat:" in info["details"]

    def test_inspect_cooling_node(self, game):
        pos = self._spot(game)
        game.game_map.cooling_nodes[(pos.x, pos.y)] = RestoreNode(node_type="cooling")

        info = EntityInspector.get_entity_at_position(game, pos)

        assert info["entity_type"] == "cooling_node"
        assert "Cooling" in info["name"]

    def test_inspect_gateway(self, game):
        pos = self._spot(game)
        game.game_map.gateway = pos

        info = EntityInspector.get_entity_at_position(game, pos)

        assert info["entity_type"] == "gateway"
        assert "Gateway" in info["name"]
        assert "Level" in info["details"]


class TestLookModeWorkflow:
    def test_complete_look_mode_workflow(self, game):
        """Enter with L, move with RIGHT, inspect the cursor tile, exit with ESC."""
        game.input_handler.handle_keydown(key(tcod.event.KeySym.L))
        assert game.look_mode
        start = Position(game.look_cursor_position.x, game.look_cursor_position.y)

        game.input_handler.handle_keydown(key(tcod.event.KeySym.RIGHT))
        assert game.look_cursor_position == Position(start.x + 1, start.y)

        info = EntityInspector.get_entity_at_position(game, game.look_cursor_position)
        assert info["name"] != ""

        game.input_handler.handle_keydown(key(tcod.event.KeySym.ESCAPE))
        assert not game.look_mode

    def test_look_mode_does_not_process_turns(self, look_game):
        start_turn = look_game.turn
        x = look_game.look_cursor_position.x

        for _ in range(5):
            look_game.input_handler.handle_keydown(key(tcod.event.KeySym.RIGHT))

        assert look_game.look_cursor_position.x == min(x + 5, GameConfig.MAP_WIDTH - 1)
        assert look_game.turn == start_turn

    def test_look_mode_doesnt_interfere_with_dialogue(self, game):
        from rsp.ui.dialogue import create_death_dialogue

        game.dialogue_state.show(create_death_dialogue())

        game.input_handler.handle_keydown(key(tcod.event.KeySym.L))

        assert game.dialogue_state.is_active()
        assert not game.look_mode

    def test_look_mode_camera_scrolling(self):
        """Camera follows the look cursor and returns to the player on exit."""
        from rsp.rendering.glyphs import GlyphsMapRenderer

        game = make_game()
        renderer = GlyphsMapRenderer(settings=game.settings)
        viewport_width = GameConfig.VIEWPORT_WIDTH(game.settings.graphics_mode)
        viewport_height = GameConfig.VIEWPORT_HEIGHT(game.settings.graphics_mode)
        can_scroll_x = GameConfig.MAP_WIDTH > viewport_width

        game.player.position.x = 25
        game.player.position.y = 25
        game.look_mode = True
        game.look_cursor_position = Position(game.player.x, game.player.y)

        initial_camera = renderer._calculate_camera_offset(game.player, game)

        if viewport_width >= GameConfig.MAP_WIDTH:
            expected_x = -(viewport_width - GameConfig.MAP_WIDTH) // 2
        else:
            expected_x = max(
                0, min(GameConfig.MAP_WIDTH - viewport_width, game.player.x - viewport_width // 2)
            )
        if viewport_height >= GameConfig.MAP_HEIGHT:
            expected_y = -(viewport_height - GameConfig.MAP_HEIGHT) // 2
        else:
            expected_y = max(
                0,
                min(GameConfig.MAP_HEIGHT - viewport_height, game.player.y - viewport_height // 2),
            )
        assert initial_camera.x == expected_x
        assert initial_camera.y == expected_y

        distance = viewport_width // 2 + 5
        game.look_cursor_position = Position(
            min(GameConfig.MAP_WIDTH - 1, game.player.x + distance), game.player.y
        )
        new_camera = renderer._calculate_camera_offset(game.player, game)
        if can_scroll_x:
            assert new_camera.x != initial_camera.x
        else:
            assert new_camera.x == expected_x

        game.look_mode = False
        assert renderer._calculate_camera_offset(game.player, game) == initial_camera
