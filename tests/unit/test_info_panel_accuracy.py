"""
The info panel tells the truth: it never reveals what the map hides, it shows
the numbers the game actually uses, and it fits on the console.
"""

from unittest.mock import Mock, patch

import pytest
import tcod

from rsp.core.config import GameConfig, GameSettings
from rsp.core.data import GameData
from rsp.entities.base import EnemyState, Position
from rsp.entities.characters import Enemy
from rsp.ui import info_panel
from rsp.ui.info_panel import InfoPanelRenderer, InfoProvider


@pytest.fixture
def game():
    from rsp.core.engine import GameEngine

    engine = GameEngine(sound_manager=Mock(), settings=GameSettings())
    if engine.dialogue_state.is_active():
        engine.dialogue_state.close()
    engine.enemy_manager.enemies.clear()
    return engine


def _far_floor(game) -> Position:
    """A floor tile well away from the player."""
    p = game.player.position
    for y in range(game.game_map.height):
        for x in range(game.game_map.width):
            pos = Position(x, y)
            if not game.game_map.is_wall(pos) and pos.grid_distance_to(p) > 15:
                return pos
    raise AssertionError("no far floor tile")


def _texts(info) -> list[str]:
    return [line["text"] for line in info["lines"]]


def _add_enemy(game, pos, enemy_type="scanner"):
    enemy = Enemy(pos, enemy_type)
    game.enemy_manager.enemies.append(enemy)
    return enemy


class TestHiddenEnemies:
    def test_look_mode_does_not_reveal_an_enemy_out_of_sight(self, game):
        pos = _far_floor(game)
        enemy = _add_enemy(game, pos)
        game.game_map.explored_tiles.add((pos.x, pos.y))
        game.visible_tiles.discard((pos.x, pos.y))
        game.game_state.threat_scan_turns = 0
        game.look_mode = True
        game.look_cursor_position = pos

        with patch.object(game.player, "can_see_enemy", return_value=False):
            info = InfoProvider.get_info_for_hover(game, None, None)
        assert info["title"] != enemy.type_data.name

        with patch.object(game.player, "can_see_enemy", return_value=True):
            info = InfoProvider.get_info_for_hover(game, None, None)
        assert info["title"] == enemy.type_data.name

    def test_threat_scan_shows_enemies_on_the_map_so_they_can_be_inspected(self, game):
        pos = _far_floor(game)
        enemy = _add_enemy(game, pos)
        game.game_map.explored_tiles.add((pos.x, pos.y))
        game.game_state.threat_scan_turns = 3
        game.look_mode = True
        game.look_cursor_position = pos
        with patch.object(game.player, "can_see_enemy", return_value=False):
            info = InfoProvider.get_info_for_hover(game, None, None)
        assert info["title"] == enemy.type_data.name


class TestTargetingCursor:
    def test_aiming_cursor_is_inspected(self, game):
        pos = _far_floor(game)
        enemy = _add_enemy(game, pos)
        game.visible_tiles.add((pos.x, pos.y))
        game.targeting_mode = True
        game.targeting_exploit = next(iter(GameData.EXPLOITS))
        game.cursor_position = pos
        with patch.object(game.player, "can_see_enemy", return_value=True):
            info = InfoProvider.get_info_for_hover(game, None, None)
        assert info["title"] == enemy.type_data.name


class TestPanelSize:
    def test_enemy_inspection_while_aiming_fits_the_panel(self, game):
        pos = _far_floor(game)
        enemy = _add_enemy(game, pos, "admin")
        enemy.disabled_turns = 2
        game.targeting_mode = True
        game.targeting_exploit = next(k for k, e in GameData.EXPLOITS.items() if e.damage > 0)
        info = InfoProvider._format_entity_info(
            game, info_panel_inspector().get_entity_at_position(game, pos)
        )
        assert len(info["lines"]) + 3 <= GameConfig.INFO_PANEL_HEIGHT

    def test_content_that_does_not_fit_ends_with_a_marker(self):
        console = tcod.console.Console(GameConfig.SCREEN_WIDTH, GameConfig.SCREEN_HEIGHT)
        lines = [{"text": f"line {i}", "color": (255, 255, 255)} for i in range(60)]
        with patch.object(
            InfoProvider, "get_info_for_hover", return_value={"title": "T", "lines": lines}
        ):
            InfoPanelRenderer.render(console, Mock())
        last_row = GameConfig.INFO_PANEL_HEIGHT - 2
        x0 = GameConfig.GAME_AREA_WIDTH()
        text = "".join(chr(c) for c in console.ch[last_row, x0:])
        assert "more" in text

    def test_panel_never_draws_past_the_last_column(self):
        console = tcod.console.Console(GameConfig.SCREEN_WIDTH, GameConfig.SCREEN_HEIGHT)
        drawn = []
        real = info_panel.render_char_safe

        def record(con, x, y, text, **kw):
            drawn.append(x + len(text) - 1)
            return real(con, x, y, text, **kw)

        lines = [{"text": "x", "color": (255, 255, 255)}] * 30
        with (
            patch.object(info_panel, "render_char_safe", side_effect=record),
            patch.object(
                InfoProvider, "get_info_for_hover", return_value={"title": "T", "lines": lines}
            ),
        ):
            InfoPanelRenderer.render(console, Mock())
        assert max(drawn) <= GameConfig.SCREEN_WIDTH - 1

    def test_inventory_draws_the_info_panel_after_the_log(self):
        from rsp.rendering.ui import UIRenderer

        calls = []
        ui = UIRenderer.__new__(UIRenderer)
        ui._clear_game_area = Mock()
        ui.render_top_status_bar = Mock()
        ui.render_system_log = Mock(side_effect=lambda *a: calls.append("log"))
        ui.render_info_panel = Mock(side_effect=lambda *a: calls.append("info"))
        ui._build_inventory_lines = Mock(side_effect=RuntimeError("stop"))
        console = tcod.console.Console(GameConfig.SCREEN_WIDTH, GameConfig.SCREEN_HEIGHT)
        with pytest.raises(RuntimeError):
            ui.render_inventory_screen(console, Mock())
        assert calls == ["log", "info"]


def info_panel_inspector():
    from rsp.utils.inspection import EntityInspector

    return EntityInspector


class TestNumbersMatchTheGame:
    def test_melee_heat_cost_includes_the_ascension_bonus(self, game):
        key, exploit = next((k, e) for k, e in GameData.EXPLOITS.items() if e.range == 1)
        game.ascension_modifiers.melee_heat_bonus = 7
        cost = game.exploit_system._calculate_heat_cost(exploit)
        assert cost == exploit.heat + 7
        info = InfoProvider._format_exploit_info(game, exploit)
        assert f"Heat: {cost}°C" in _texts(info)[0]

    def test_enemy_vision_includes_ascension_bonus(self, game):
        enemy = _add_enemy(game, _far_floor(game))
        enemy._vision_bonus = 3
        details = info_panel_inspector()._inspect_enemy(enemy, game)["details"]
        assert f"Vision: {enemy.type_data.vision + 3}" in details

    def test_player_inspection_lists_traffic_masquerade(self, game):
        game.player.temporary_effects["traffic_masquerade_turns"] = 4
        details = info_panel_inspector()._inspect_player(game)["details"]
        assert "Invisible (4 turns)" in details


class TestDefaultInfo:
    def test_an_active_admin_is_named_as_seeing_you(self, game):
        _add_enemy(game, _far_floor(game), "admin")
        line = InfoProvider._awareness_line(game.enemy_manager.enemies)
        assert line["text"] == "! Admin sees you"

    def test_a_disabled_admin_is_not(self, game):
        admin = _add_enemy(game, _far_floor(game), "admin")
        admin.disabled_turns = 2
        line = InfoProvider._awareness_line(game.enemy_manager.enemies)
        assert "Admin" not in line["text"]

    def test_disabled_enemies_are_not_hunting(self, game):
        hunter = _add_enemy(game, _far_floor(game))
        hunter.state = EnemyState.HOSTILE
        hunter.disabled_turns = 3
        line = InfoProvider._awareness_line(game.enemy_manager.enemies)
        assert "Hunting" not in line["text"]

    def test_help_prompt_uses_the_games_own_bindings(self, game):
        mapper = Mock()
        mapper.get_key_hint.return_value = "F1"
        mapper.get_button_hint.return_value = "Back"
        game.input_mapper = mapper
        with patch("rsp.ui.help_hints.get_last_device", return_value=None):
            text = _texts(InfoProvider.get_default_info(game))[-1]
        assert text == "Press F1 for help"

    def test_help_prompt_names_the_gamepad_button_for_gamepad_players(self, game):
        from rsp.input.device_tracker import InputDeviceType

        mapper = Mock()
        mapper.get_key_hint.return_value = "F1"
        mapper.get_button_hint.return_value = "Back"
        game.input_mapper = mapper
        with patch("rsp.ui.help_hints.get_last_device", return_value=InputDeviceType.GAMEPAD):
            text = _texts(InfoProvider.get_default_info(game))[-1]
        assert text == "Press Back for help"
