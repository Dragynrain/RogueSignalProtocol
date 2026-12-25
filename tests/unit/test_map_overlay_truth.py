"""
Map overlays never imply safety or reveal hidden terrain: the Admin's cone
covers everything it sees (all of it, through invisibility), and the hover
border does not tell floors from walls on tiles the player has not explored.
"""

from unittest.mock import Mock

from rsp.entities.base import EnemyState, Position
from tests.unit.test_graphics_overlays import _renderer, engine  # noqa: F401


def _floor_tiles(game):
    return {
        (x, y)
        for x in range(game.game_map.width)
        for y in range(game.game_map.height)
        if not game.game_map.is_wall(Position(x, y))
    }


def _spawn(game, kind):
    p = game.player.position
    for dx in range(2, 12):
        pos = Position(p.x + dx, p.y)
        if game.game_map.is_valid_position(pos) and not game.game_map.is_wall(pos):
            return game.enemy_manager.spawn_enemy(pos, kind)
    raise AssertionError("no free tile")


class TestAdminCone:
    """The Admin always sees the player, wherever both are. A cone over every
    visible tile flooded the map red and hid the other cones, so the Admin has
    no cone and the info panel says it sees you (see test_info_panel_accuracy)."""

    def test_admin_draws_no_cone(self, engine):  # noqa: F811
        r, *_ = _renderer()
        engine.enemy_manager.enemies.clear()
        admin = _spawn(engine, "admin")
        admin.state = EnemyState.HOSTILE
        engine.player.can_see_enemy = Mock(return_value=True)
        drawn = []
        r._draw_vision_cones = Mock(side_effect=lambda tiles, *a: drawn.append(tiles))
        r._render_vision_overlays(engine, r._calculate_camera_offset(engine.player, engine), 8)
        assert not drawn or not drawn[0]

    def test_invisibility_hides_the_other_cones(self, engine):  # noqa: F811
        r, *_ = _renderer()
        engine.player.temporary_effects["traffic_masquerade_turns"] = 5
        engine.player.can_see_enemy = Mock(return_value=True)
        drawn = []
        r._draw_vision_cones = Mock(side_effect=lambda tiles, *a: drawn.append(tiles))
        r._render_vision_overlays(engine, r._calculate_camera_offset(engine.player, engine), 8)
        assert not drawn or not drawn[0]


class TestHoverOnUnexploredTiles:
    def _hover_color(self, engine, pos):  # noqa: F811
        r, *_ = _renderer()
        engine.look_mode = engine.targeting_mode = engine.show_inventory = False
        engine.show_lore_viewer = engine.show_help = False
        engine.mouse_hover_world_pos = pos
        r._is_in_viewport = Mock(return_value=True)
        colors = []
        r._draw_outline_box = Mock(
            side_effect=lambda renderer, rect, color, **k: colors.append(color)
        )
        r._render_hover_highlight(engine, Position(0, 0))
        return colors[0]

    def test_unexplored_wall_and_floor_look_the_same(self, engine):  # noqa: F811
        game_map = engine.game_map
        wall = next(
            Position(x, y)
            for x in range(game_map.width)
            for y in range(game_map.height)
            if game_map.is_wall(Position(x, y))
        )
        floor = next(
            Position(x, y)
            for x in range(game_map.width)
            for y in range(game_map.height)
            if not game_map.is_wall(Position(x, y))
        )
        for pos in (wall, floor):
            game_map.explored_tiles.discard((pos.x, pos.y))
            engine.visible_tiles.discard((pos.x, pos.y))
        assert self._hover_color(engine, wall) == self._hover_color(engine, floor)

    def test_explored_tiles_still_show_walkability(self, engine):  # noqa: F811
        game_map = engine.game_map
        p = engine.player.position
        floor = next(
            Position(p.x + dx, p.y + dy)
            for dx in (-1, 0, 1)
            for dy in (-1, 0, 1)
            if (dx, dy) != (0, 0) and not game_map.is_wall(Position(p.x + dx, p.y + dy))
        )
        wall = next(
            Position(x, y)
            for x in range(game_map.width)
            for y in range(game_map.height)
            if game_map.is_wall(Position(x, y))
        )
        game_map.explored_tiles.update({(floor.x, floor.y), (wall.x, wall.y)})
        assert self._hover_color(engine, floor) != self._hover_color(engine, wall)


class TestGlyphModeMatches:
    def test_glyph_admin_draws_no_overlay(self, engine):  # noqa: F811
        from rsp.rendering.glyphs import GlyphsMapRenderer

        r = GlyphsMapRenderer(settings=engine.settings)
        hunter = engine.enemies[0]
        admin = _spawn(engine, "admin")
        engine.player.can_see_enemy = Mock(return_value=True)
        drawn = []
        r._render_enemy_vision_range = Mock(side_effect=lambda con, enemy, *a: drawn.append(enemy))
        r._render_vision_overlays(Mock(), engine, Position(0, 0), 8)
        assert hunter in drawn and admin not in drawn


class TestTargetingZonesStayOnTheMap:
    def test_range_and_blast_zones_are_clipped_to_the_map(self, engine):  # noqa: F811
        from rsp.core.data import GameData
        from rsp.entities.base import TargetingMode

        r, *_ = _renderer()
        key = next(k for k, e in GameData.EXPLOITS.items() if e.targeting == TargetingMode.AREA)
        engine.targeting_mode, engine.look_mode = True, False
        engine.targeting_exploit = key
        engine.cursor_position = Position(0, 0)
        engine.player.position = Position(0, 0)
        zones = []
        r._draw_zone = Mock(side_effect=lambda tiles, *a: zones.append(tiles))
        r._render_targeting_zones(engine, Position(0, 0))
        w, h = engine.game_map.width, engine.game_map.height
        assert zones and all(0 <= x < w and 0 <= y < h for zone in zones for x, y in zone)
