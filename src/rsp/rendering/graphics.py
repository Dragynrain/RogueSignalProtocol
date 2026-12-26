#!/usr/bin/env python3
"""
Game Rendering Graphics
SDL sprite/texture-based rendering.
"""

import logging
import math
import time

from tcod.sdl.render import BlendMode

from rsp.core.config import GameConfig
from rsp.core.data import GameData
from rsp.entities.base import Colors, EnemyState, Position, TargetingMode
from rsp.rendering.base import MapRendererBase, can_render_at_position
from rsp.rendering.hit_feedback import HitFeedback, number_cells
from rsp.rendering.overlay_rules import (
    arrow_color,
    arrow_rect,
    arrow_step,
    corner_arrow_rect,
    edge_strips,
    halo_tint,
    health_bar_rects,
    merge_vision_cones,
    open_sides,
    path_dots,
    trace_vignette_alpha,
    vignette_bands,
    vision_rank,
)
from rsp.rendering.player_ring import ring_alpha, ring_rect, ring_size
from rsp.rendering.sprite_glow import glow_dest, glow_pulse
from rsp.rendering.state_markers import marker_kind, marker_rect, pip_rect
from rsp.rendering.terrain_tiles import blind_join_key, wall_join_key
from rsp.utils.color_thresholds import ColorThresholdManager
from rsp.utils.colors import ColorManager

# Module-level constant for resetting texture color_mod after tinting
NORMAL_TINT = Colors.PURE_WHITE

# Keys of overlays.vision_cones in graphics_tiles.json, by overlay_rules.vision_rank
CONE_STATES = ("unaware", "alert", "hostile")


class GraphicsMapRenderer(MapRendererBase):
    """Renders the game map using SDL sprites/textures."""

    def __init__(self, tile_manager=None, context=None, settings=None):
        """See MapRendererBase; also keeps the hit numbers between frames."""
        super().__init__(tile_manager=tile_manager, context=context, settings=settings)
        self.hit_feedback = HitFeedback()

    def _setting(self, name: str) -> bool:
        """Whether a yes/no player setting is on."""
        return getattr(self.settings, name, False) is True

    def _sprite_texture(self, name: str, phase: int):
        """A sprite's idle frame, or its still tile with reduced motion on."""
        if self._setting("reduced_motion"):
            return self.tile_manager.get_tile(name)
        return self.tile_manager.get_animated_tile(name, time.time(), phase, 0)

    def _terrain_texture(self, game, world_pos: Position, hide_blind_spot: bool = False):
        """Terrain texture for a map position: a wall joined to its neighbours
        (face strip and lit edges where it meets floor), a blind spot dithered
        into the floor where it meets floor, or a floor variant chosen by
        position. Positions off the map count as wall."""
        game_map = game.game_map

        def is_wall(x: int, y: int) -> bool:
            pos = Position(x, y)
            return not pos.is_valid(
                GameConfig.MAP_WIDTH, GameConfig.MAP_HEIGHT
            ) or game_map.is_wall(pos)

        if game_map.is_wall(world_pos):
            edge = tuple(self._mood(game)["edge_color"])
            return self.tile_manager.get_wall_tile(
                wall_join_key(world_pos.x, world_pos.y, is_wall), edge_color=edge
            )
        if not hide_blind_spot and game_map.is_blind_spot(world_pos):
            key = blind_join_key(
                world_pos.x,
                world_pos.y,
                lambda x, y: game_map.is_blind_spot(Position(x, y)),
                is_wall,
            )
            return self.tile_manager.get_blind_tile(key)
        return self.tile_manager.get_floor_tile(world_pos.x, world_pos.y)

    def _mood(self, game) -> dict:
        """The current network's look (TileManager.mood): terrain tint and wall edge colour."""
        name = GameConfig.get_network_configs()[game.game_state.level]["name"]
        return self.tile_manager.mood(name)

    def _draw_glow(
        self,
        renderer,
        entity_name: str,
        tile_rect,
        phase_x: int,
        phase_y: int,
        tint=None,
        white: bool = False,
    ):
        """Draw a sprite's glow (sprite_glow.py) under where the sprite will go,
        breathing slowly (glow_pulse). The phase is the map position for fixed
        sprites and an id for moving ones, so a step never makes it jump. A tint is for
        tintable sprites, whose glow is white, or with white=True for any sprite
        whose halo shows a state (enemy alert, player status)."""
        if white:
            texture = self.tile_manager.get_glow(entity_name, white=True)
        else:
            texture = self.tile_manager.get_glow(entity_name)
        self._draw_glow_texture(renderer, texture, tile_rect, phase_x, phase_y, tint)

    def _draw_pickup_glow(self, renderer, name: str, tile_rect, x: int, y: int):
        """A pickup's halo: one pale colour for all of them, so that a red or
        orange pickup is not taken for an enemy."""
        tint = tuple(self.tile_manager.tile_mappings["glow"]["pickup_tint"])
        self._draw_glow(renderer, name, tile_rect, x, y, tint=tint, white=True)

    def _draw_glow_texture(
        self, renderer, texture, tile_rect, phase_x: int, phase_y: int, tint=None
    ):
        """Draw a glow texture round tile_rect. The margin follows the rect's
        size, so a sprite drawn smaller than its tile keeps its halo in scale."""
        if texture is None:
            return
        glow = self.tile_manager.tile_mappings["glow"]
        pulse = 1.0
        if not self._setting("reduced_motion"):
            pulse = glow_pulse(time.time(), phase_x, phase_y, glow["pulse_hz"], glow["pulse_low"])
        texture.alpha_mod = round(255 * pulse)
        if tint is not None:
            texture.color_mod = tint
        margin = round(
            self.tile_manager.glow_margin() * tile_rect[2] / self.tile_manager.tile_width
        )
        renderer.copy(texture, dest=glow_dest(tile_rect, margin))
        if tint is not None:
            texture.color_mod = NORMAL_TINT

    def render_sprites_layer(self, game):
        """
        Render all sprite textures directly to SDL renderer (Layers 1 & 2).
        This includes terrain (floors, walls), items, and entities (player, enemies).

        Should only be called in graphics mode.
        """
        if not self._should_use_graphics():
            logging.warning("render_sprites_layer called but graphics mode not available")
            return

        # A window resized or moved to another display may need bigger tiles
        self.tile_manager.check_and_handle_resize()

        renderer = self.context.sdl_renderer
        camera_offset = self._calculate_camera_offset(game.player, game)
        vision_range = game.player.get_vision_range()

        # LAYER 1: Render terrain sprites (floors, walls) for visible and remembered tiles
        viewport_width, viewport_height = self.viewport_size()

        terrain_tint = tuple(self._mood(game)["terrain_tint"])

        for viewport_x in range(viewport_width):
            for viewport_y in range(viewport_height):
                world_x = viewport_x + camera_offset.x
                world_y = viewport_y + camera_offset.y
                world_pos = Position(world_x, world_y)

                if not world_pos.is_valid(GameConfig.MAP_WIDTH, GameConfig.MAP_HEIGHT):
                    continue

                # Console coordinates (for SDL rendering)
                console_x = viewport_x
                console_y = viewport_y + GameConfig.STATUS_BAR_HEIGHT()

                # Check visibility using shared helper
                can_see = can_render_at_position(game, world_pos, vision_range)

                # Check if tile has been explored (for fog of war)
                explored = (world_x, world_y) in game.game_map.explored_tiles

                if can_see:
                    # Currently visible - full brightness, in the network's tint
                    texture = self._terrain_texture(game, world_pos)

                    if texture:
                        tile_rect = self._get_tile_rect(console_x, console_y)
                        texture.color_mod = terrain_tint
                        renderer.copy(texture, dest=tile_rect)
                        texture.color_mod = NORMAL_TINT
                    else:
                        # Fail fast on missing textures - better for debugging
                        if game.game_map.is_wall(world_pos):
                            terrain_type = "wall"
                        elif game.game_map.is_blind_spot(world_pos):
                            terrain_type = "blind_spot"
                        else:
                            terrain_type = "floor"
                        logging.error(
                            f"CRITICAL: Missing required texture for {terrain_type} - graphics mode cannot continue"
                        )
                        raise RuntimeError(f"Missing required texture: {terrain_type}")
                elif explored:
                    # Explored but not currently visible - dimmed (fog of war)
                    # Check for undiscovered special nodes - render as floor instead of blind spot
                    has_undiscovered_node = (
                        game.game_map.is_cooling_node(world_pos)
                        or game.game_map.is_cpu_recovery_node(world_pos)
                        or game.game_map.is_ghost_node(world_pos)
                    ) and (
                        not hasattr(game.game_state, "revealed_special_nodes")
                        or (world_x, world_y) not in game.game_state.revealed_special_nodes
                    )

                    # Undiscovered special nodes render as floor, not blind spot
                    texture = self._terrain_texture(
                        game, world_pos, hide_blind_spot=has_undiscovered_node
                    )

                    if texture:
                        tile_rect = self._get_tile_rect(console_x, console_y)
                        # Dim the texture for fog of war effect, in the network's tint
                        explored_tint = ColorManager.get_tint_color("explored")
                        texture.color_mod = tuple(
                            e * t // 255 for e, t in zip(explored_tint, terrain_tint, strict=True)
                        )
                        renderer.copy(texture, dest=tile_rect)
                        # Reset color mod
                        texture.color_mod = NORMAL_TINT
                else:
                    # Never explored: faint static, so the unknown reads as network
                    texture = self.tile_manager.get_unexplored_tile(world_x, world_y)
                    if texture:
                        renderer.copy(texture, dest=self._get_tile_rect(console_x, console_y))

        # LAYER 1B: Enemy vision cones, under every sprite so they never recolour one
        self._render_vision_overlays(game, camera_offset, vision_range)

        # LAYER 1C: Targeting range and blast area, also under every sprite
        self._render_targeting_zones(game, camera_offset)

        # LAYER 1D: The ring that marks the player, on the floor under every figure
        self._render_player_ring(game, camera_offset)

        # LAYER 2A: Render item sprites with tinting for tintable items
        # Code hacks
        for (world_x, world_y), code_hack in game.game_map.code_hacks.items():
            world_pos = Position(world_x, world_y)
            can_see = can_render_at_position(game, world_pos, vision_range)

            if can_see and self._is_in_viewport(world_x, world_y, camera_offset):
                console_x, console_y = self._world_to_console(world_x, world_y, camera_offset)

                texture = self.tile_manager.get_tile("codehack")
                if texture:
                    # Apply tint if tintable
                    if self.tile_manager.is_tintable("codehack"):
                        # Map color name to RGB
                        color_map = {
                            "crimson": Colors.CRIMSON,
                            "azure": Colors.AZURE,
                            "emerald": Colors.EMERALD,
                            "golden": Colors.GOLDEN,
                            "violet": Colors.VIOLET,
                            "silver": Colors.SILVER,
                        }
                        tint_color = color_map.get(code_hack.color_name.lower(), Colors.WHITE)
                        texture.color_mod = tint_color

                    tile_rect = self._get_tile_rect(console_x, console_y)
                    self._draw_pickup_glow(renderer, "codehack", tile_rect, world_x, world_y)
                    renderer.copy(texture, dest=tile_rect)
                    self._draw_code_pips(renderer, code_hack.color_name.lower(), tile_rect)

                    # Reset color mod
                    if self.tile_manager.is_tintable("codehack"):
                        texture.color_mod = NORMAL_TINT

        # Exploit pickups
        for (world_x, world_y), exploit_item in game.game_map.exploit_pickups.items():
            world_pos = Position(world_x, world_y)
            can_see = can_render_at_position(game, world_pos, vision_range)

            if can_see and self._is_in_viewport(world_x, world_y, camera_offset):
                screen_x, screen_y = self._world_to_console(world_x, world_y, camera_offset)

                # All exploits use the same "exploit" sprite, tinted by category
                texture = self.tile_manager.get_tile("exploit")

                if texture:
                    tint_color = None
                    # Apply tint if tintable
                    if self.tile_manager.is_tintable("exploit"):
                        if exploit_item.exploit_key in GameData.EXPLOITS:
                            exploit_def = GameData.EXPLOITS[exploit_item.exploit_key]
                            exploit_category = exploit_def.category
                            # Get exploit color from config
                            tint_color = ColorManager.get_exploit_color(exploit_category)
                            texture.color_mod = tint_color

                    tile_rect = self._get_tile_rect(screen_x, screen_y)
                    self._draw_pickup_glow(renderer, "exploit", tile_rect, world_x, world_y)
                    renderer.copy(texture, dest=tile_rect)

                    # Reset color mod
                    if self.tile_manager.is_tintable("exploit"):
                        texture.color_mod = NORMAL_TINT

        # Resource nodes (cooling, CPU, ghost)
        for screen_x in range(viewport_width):
            for screen_y in range(viewport_height):
                world_x = screen_x + camera_offset.x
                world_y = screen_y + camera_offset.y
                world_pos = Position(world_x, world_y)
                # Account for status bar offset (sprites rendered at screen_y + 1)
                render_screen_y = screen_y + GameConfig.STATUS_BAR_HEIGHT()

                if not world_pos.is_valid(GameConfig.MAP_WIDTH, GameConfig.MAP_HEIGHT):
                    continue

                # Check visibility and discovery state
                can_see = can_render_at_position(game, world_pos, vision_range)

                pos_tuple = (world_x, world_y)
                is_explored = pos_tuple in game.game_map.explored_tiles
                is_discovered = (
                    hasattr(game.game_state, "revealed_special_nodes")
                    and pos_tuple in game.game_state.revealed_special_nodes
                )

                # Determine node type
                node_type = None
                node_memory_key = None
                if game.game_map.is_cooling_node(world_pos):
                    node_type = "cooling_node"
                    node_memory_key = "cooling"
                elif game.game_map.is_cpu_recovery_node(world_pos):
                    node_type = "cpu_node"
                    node_memory_key = "cpu"
                elif game.game_map.is_ghost_node(world_pos):
                    node_type = "ghost_node"
                    node_memory_key = "ghost"

                if node_type:
                    if can_see:
                        # Currently visible - full brightness, auto-discover
                        if not is_discovered:
                            if not hasattr(game.game_state, "revealed_special_nodes"):
                                game.game_state.revealed_special_nodes = {}
                            game.game_state.revealed_special_nodes[pos_tuple] = node_memory_key
                        texture = self.tile_manager.get_tile(node_type)
                        if texture:
                            tile_rect = self._get_tile_rect(screen_x, render_screen_y)
                            self._draw_pickup_glow(renderer, node_type, tile_rect, world_x, world_y)
                            renderer.copy(texture, dest=tile_rect)
                    elif is_discovered and is_explored:
                        # Discovered and explored but not currently visible - dimmed
                        texture = self.tile_manager.get_tile(node_type)
                        if texture:
                            tile_rect = self._get_tile_rect(screen_x, render_screen_y)
                            # Dim the texture for fog of war effect
                            explored_tint = ColorManager.get_tint_color("explored")
                            texture.color_mod = explored_tint
                            renderer.copy(texture, dest=tile_rect)
                            # Reset color mod
                            texture.color_mod = NORMAL_TINT

        # Permanent upgrades
        for (world_x, world_y), upgrade_key in game.game_map.permanent_upgrades.items():
            world_pos = Position(world_x, world_y)
            can_see = can_render_at_position(game, world_pos, vision_range)

            if can_see and self._is_in_viewport(world_x, world_y, camera_offset):
                screen_x, screen_y = self._world_to_console(world_x, world_y, camera_offset)

                # Map upgrade key to sprite name
                upgrade_sprite_map = {
                    "ram_boost": "ram_upgrade",
                    "cpu_boost": "cpu_upgrade",
                    "heat_boost": "cooling_upgrade",
                }
                sprite_name = upgrade_sprite_map.get(upgrade_key)
                if sprite_name:
                    texture = self.tile_manager.get_tile(sprite_name)
                    if texture:
                        tile_rect = self._get_tile_rect(screen_x, screen_y)
                        self._draw_pickup_glow(renderer, sprite_name, tile_rect, world_x, world_y)
                        renderer.copy(texture, dest=tile_rect)

        # Story fragments
        for (world_x, world_y), story_fragment in game.game_map.story_fragments.items():
            world_pos = Position(world_x, world_y)
            can_see = can_render_at_position(game, world_pos, vision_range)

            if can_see and self._is_in_viewport(world_x, world_y, camera_offset):
                screen_x, screen_y = self._world_to_console(world_x, world_y, camera_offset)

                # Render story fragment sprite
                texture = self.tile_manager.get_tile("story_fragment")
                if texture:
                    tile_rect = self._get_tile_rect(screen_x, screen_y)
                    self._draw_pickup_glow(renderer, "story_fragment", tile_rect, world_x, world_y)
                    renderer.copy(texture, dest=tile_rect)

                    # Add rainbow pulsing ring around data fragment (uses outline box like enemies)
                    rainbow_color = self._get_rainbow_color()
                    pulse_intensity = self._get_pulse_intensity(
                        pulse_speed=1.34
                    )  # Consistent with enemy pulses
                    pulsed_rainbow = tuple(int(c * pulse_intensity) for c in rainbow_color)
                    self._draw_outline_box(renderer, tile_rect, pulsed_rainbow, thickness=2)

        # Gateway
        if game.game_map.gateway and self._is_in_viewport(
            game.game_map.gateway.x, game.game_map.gateway.y, camera_offset
        ):
            screen_x, screen_y = self._world_to_console(
                game.game_map.gateway.x, game.game_map.gateway.y, camera_offset
            )

            distance = game.player.position.distance_to(game.game_map.gateway)
            # Check if player can see the gateway (respecting walls)
            can_see = distance <= vision_range and (
                game.player.can_see_through_walls()
                or game.game_map.has_line_of_sight(game.player.position, game.game_map.gateway)
            )

            if can_see:
                # Render gateway sprite
                texture = self.tile_manager.get_tile("gateway")
                if texture:
                    tile_rect = self._get_tile_rect(screen_x, screen_y)
                    self._draw_glow(
                        renderer,
                        "gateway",
                        tile_rect,
                        game.game_map.gateway.x,
                        game.game_map.gateway.y,
                    )
                    renderer.copy(texture, dest=tile_rect)
                else:
                    logging.warning("render_sprites_layer: Gateway texture not found!")
                # Add to memory system
                if not hasattr(game.game_state, "revealed_special_nodes"):
                    game.game_state.revealed_special_nodes = {}
                gateway_pos = (game.game_map.gateway.x, game.game_map.gateway.y)
                game.game_state.revealed_special_nodes[gateway_pos] = "gateway"
            else:
                # Check if gateway was previously seen (in memory)
                gateway_pos = (game.game_map.gateway.x, game.game_map.gateway.y)
                if (
                    hasattr(game.game_state, "revealed_special_nodes")
                    and gateway_pos in game.game_state.revealed_special_nodes
                    and game.game_state.revealed_special_nodes[gateway_pos] == "gateway"
                ):
                    # Render gateway sprite with dimmed appearance
                    texture = self.tile_manager.get_tile("gateway")
                    if texture:
                        dimmed_tint = ColorManager.get_tint_color("dimmed")
                        tile_rect = self._get_tile_rect(screen_x, screen_y)
                        # Use color_mod to dim the sprite (70% brightness for memory)
                        texture.color_mod = dimmed_tint
                        renderer.copy(texture, dest=tile_rect)
                        # Reset color_mod
                        texture.color_mod = NORMAL_TINT

        # LAYER 2B: Render entity sprites (enemies, player)
        # Enemies
        # Drawn after every sprite
        markers = []  # (kind, tile rect)
        health_bars = []  # (tile rect, share of CPU left)
        for enemy in game.enemies:
            if self._is_in_viewport(enemy.x, enemy.y, camera_offset):
                screen_x, screen_y = self._world_to_console(enemy.x, enemy.y, camera_offset)

                threat_scan_active = game.game_state.threat_scan_turns > 0
                can_see_enemy = game.player.can_see_enemy(enemy, game.game_map)

                if can_see_enemy or threat_scan_active:
                    # Get enemy type name for tile lookup
                    enemy_type_name = enemy.type_data.symbol  # Use symbol as identifier
                    # Map enemy symbols to type names
                    enemy_name_map = {
                        "S": "Scanner",
                        "P": "Patrol",
                        "B": "Bot",
                        "H": "Hunter",
                        "V": "Virus",
                        "I": "Inhibitor",
                        "F": "Firewall",
                        "A": "Admin Avatar",
                    }
                    enemy_type = enemy_name_map.get(enemy_type_name, enemy_type_name)
                    # Idle frames where configured (the Admin), else the static tile
                    texture = self._sprite_texture(enemy_type, enemy.id)

                    if texture:
                        tile_rect = self._get_tile_rect(screen_x, screen_y)
                        # Alert state shows in the halo: its own colour while
                        # unaware, the state colour when alert, hostile or disabled.
                        state_tint = halo_tint(
                            enemy.state, enemy.disabled_turns, self._enemy_state_colors()
                        )
                        self._draw_glow(
                            renderer,
                            enemy_type,
                            tile_rect,
                            enemy.id,
                            0,
                            tint=state_tint,
                            white=state_tint is not None,
                        )
                        renderer.copy(texture, dest=tile_rect)

                        kind = marker_kind(enemy.state, enemy.disabled_turns)
                        if kind:
                            markers.append((kind, tile_rect))
                        if 0 < enemy.cpu < enemy.max_cpu:
                            health_bars.append((tile_rect, enemy.cpu / enemy.max_cpu))

        # Player
        if self._is_in_viewport(game.player.x, game.player.y, camera_offset):
            player_screen_x, player_screen_y = self._world_to_console(
                game.player.x, game.player.y, camera_offset
            )

            texture = self._sprite_texture("player", 0)
            if texture:
                tile_rect = self._get_tile_rect(player_screen_x, player_screen_y)
                status = self._player_status_color(game)
                self._draw_glow(
                    renderer,
                    "player",
                    tile_rect,
                    0,
                    0,
                    tint=status,
                    white=status is not None,
                )
                renderer.copy(texture, dest=tile_rect)

        for tile_rect, share in health_bars:
            self._draw_health_bar(tile_rect, share)
        self._fill_top_strip()
        for kind, tile_rect in markers:
            self._draw_state_marker(renderer, kind, tile_rect)

    def _render_player_ring(self, game, camera_offset: Position):
        """Draw the white ring (player_ring.py) under the player."""
        player = game.player
        if not self._is_in_viewport(player.x, player.y, camera_offset):
            return
        tile_rect = self._get_tile_rect(*self._world_to_console(player.x, player.y, camera_offset))
        self._draw_player_ring(self.context.sdl_renderer, tile_rect)

    def _draw_player_ring(self, renderer, tile_rect):
        """Draw the ring round a tile, in scale with a tile drawn at another size."""
        texture = self.tile_manager.get_player_ring()
        if texture is None:
            return
        cfg = self.tile_manager.tile_mappings["overlays"]["player_ring"]
        full = self.tile_manager.tile_width
        size = tuple(round(s * tile_rect[2] / full) for s in ring_size(full, cfg))
        texture.alpha_mod = ring_alpha(time.time(), cfg, self._setting("reduced_motion"))
        renderer.copy(texture, dest=ring_rect(tile_rect, size, cfg))

    def _draw_health_bar(self, tile_rect, share: float):
        """A damaged enemy's CPU left, as a white bar along its tile's bottom. The
        sprite keeps its colour: a red tint made yellow enemies look orange."""
        height = self.tile_manager.tile_mappings["overlays"]["health_bar"]["height"]
        back, fill = health_bar_rects(tile_rect, share, height)
        self._fill_rects([(back, Colors.BLACK, 0.85), (fill, Colors.PURE_WHITE, 1.0)])

    def _draw_code_pips(self, renderer, color_name: str, tile_rect):
        """Draw a code hack colour's pips (state_markers.py) in its tile's corner."""
        texture = self.tile_manager.get_code_pips(color_name)
        if texture:
            scale = self.tile_manager.tile_mappings["overlays"]["code_pips"]["scale"]
            renderer.copy(texture, dest=pip_rect(tile_rect, scale))

    def _fill_top_strip(self):
        """Panel colour between the status bar and the first map row. The map starts
        one whole tile down, which is taller than the status bar."""
        rect = self._map_view_rect()
        if rect:
            self._fill_rects([((0, 0, rect[2], rect[1]), Colors.UI_BG, 1.0)])

    def _draw_state_marker(self, renderer, kind: str, tile_rect):
        """Draw an enemy state badge (state_markers.py) in a tile's corner."""
        texture = self.tile_manager.get_state_marker(kind)
        if texture:
            scale = self.tile_manager.tile_mappings["overlays"]["state_markers"]["scale"]
            renderer.copy(texture, dest=marker_rect(tile_rect, scale))

    def render_overlay_layer(self, game):
        """
        Render overlay elements in graphics mode (vision ranges, movement prediction, targeting).
        This layer renders between status effects and console UI.
        """
        if not self._should_use_graphics():
            return

        camera_offset = self._calculate_camera_offset(game.player, game)
        vision_range = game.player.get_vision_range()

        # Render enemy movement prediction sprites
        self._render_movement_prediction(game, camera_offset, vision_range)

        # Red frame round the map view as trace climbs, or when the player is hit
        now = time.time()
        self.hit_feedback.observe(game, now)
        self._render_trace_vignette(game, self.hit_feedback.player_flash(now))

        # Render targeting cursor for look mode or targeting mode
        self._render_targeting_cursor(game, camera_offset)

        # Render mouse hover highlight (if not in special modes)
        self._render_hover_highlight(game, camera_offset)

        # CPU lost or gained, over everything else on the map
        self._render_hit_numbers(camera_offset, now)

    def _render_hit_numbers(self, camera_offset: Position, now: float):
        """Draw the numbers of hit_feedback.py, rising from their tile and fading
        near the end. With Reduced Motion they stay in place."""
        still = self._setting("reduced_motion")
        stacked = {}
        rects = []
        for hit in self.hit_feedback.active(now):
            if not self._is_in_viewport(hit.x, hit.y, camera_offset):
                continue
            x, y, w, h = self._get_tile_rect(*self._world_to_console(hit.x, hit.y, camera_offset))
            cell = max(2, h // 16)
            row = stacked.get((hit.x, hit.y), 0)
            stacked[(hit.x, hit.y)] = row + 1
            rise = 0 if still else round(h * 0.6 * hit.progress)
            cells, width = number_cells(hit.text)
            left = x + (w - width * cell) // 2
            top = y - 5 * cell - rise - row * 7 * cell  # just above the tile
            alpha = min(1.0, (1 - hit.progress) * 3)
            squares = [(left + cx * cell, top + cy * cell) for cx, cy in cells]
            # A dark outline first, so the number reads on any floor or cone
            edge = max(1, cell // 2)
            size = cell + 2 * edge
            rects += [
                ((sx - edge, sy - edge, size, size), Colors.BLACK, alpha) for sx, sy in squares
            ]
            rects += [((sx, sy, cell, cell), hit.color, alpha) for sx, sy in squares]
        if rects:
            self._fill_rects(rects)

    def _map_view_rect(self) -> tuple[int, int, int, int] | None:
        """Pixel rect of the visible map view: from the first map row down to the
        bottom panel and across to the side panels, which are drawn opaque over
        the map. None when the window size is unknown."""
        window_width, window_height = self._get_sdl_window_dimensions()
        if not window_width or not window_height:
            return None
        _, top = self._grid_to_pixel(0, GameConfig.STATUS_BAR_HEIGHT())
        right = window_width * GameConfig.GAME_AREA_WIDTH() // GameConfig.SCREEN_WIDTH
        bottom = window_height * GameConfig.PANEL_Y() // GameConfig.SCREEN_HEIGHT
        return (0, top, right, bottom - top)

    def _render_trace_vignette(self, game, hit_flash: float = 0.0):
        """A pulsing red frame round the map view once trace passes the configured
        start (overlay_rules.trace_vignette_alpha), so a high trace reads as urgent
        without tinting the map itself. hit_flash (0 to 1) lights the same frame
        for a moment when the player is hit, unless Reduced Motion is on."""
        cfg = self.tile_manager.tile_mappings["overlays"]["trace_vignette"]
        if self._setting("reduced_motion"):
            cfg = {**cfg, "pulse_low": 1.0}  # steady, at full strength
        alpha = trace_vignette_alpha(game.player.trace_level, time.time(), cfg)
        if not self._setting("reduced_motion"):
            alpha = max(alpha, round(cfg["hit_alpha"] * hit_flash))
        if alpha <= 0:
            return
        rect = self._map_view_rect()
        if rect is None:
            return
        width = max(1, round(self.tile_manager.tile_width * cfg["width"]))
        renderer = self.context.sdl_renderer
        old_blend_mode = renderer.draw_blend_mode
        renderer.draw_blend_mode = BlendMode.BLEND
        red = ColorManager.get_enemy_state_color("hostile")
        for band, band_alpha in vignette_bands(rect, alpha, width):
            self._draw_outline_box(renderer, band, (*red, band_alpha), thickness=1)
        renderer.draw_blend_mode = old_blend_mode

    def _enemy_state_colors(self) -> dict:
        """Halo colours for enemy states, from the colour config."""
        return {
            state: ColorManager.get_enemy_state_color(state)
            for state in ("unaware", "alert", "hostile", "disabled")
        }

    def _player_status_color(self, game):
        """Halo colour for the player's status (low CPU, invisible, virus, slowed),
        or None to keep the player's own cyan halo."""
        player_color = ColorThresholdManager.get_player_color(game.player)
        return {
            Colors.RED: Colors.RED,
            Colors.YELLOW: Colors.INVISIBLE,
            Colors.VIRUS: Colors.VIRUS,
            Colors.CYAN: Colors.SLOW,
        }.get(player_color)

    def render_particles_layer(self, game):
        """
        Render particle effects over EVERYTHING including UI (Layer 4).

        Particles render in screen space (not viewport-clipped) to allow
        dramatic explosion effects that can spill over UI panels.

        Should only be called in graphics mode, after console UI is rendered.
        """
        if not self._should_use_graphics():
            return

        if not hasattr(game, "particle_system") or game.particle_system is None:
            return

        renderer = self.context.sdl_renderer
        camera_offset = self._calculate_camera_offset(game.player, game)

        # Get full screen dimensions (not viewport-limited)
        screen_pixel_width = GameConfig.SCREEN_WIDTH * self.tile_manager.tile_width
        screen_pixel_height = GameConfig.SCREEN_HEIGHT * self.tile_manager.tile_height

        # Use full map dimensions for particle rendering (no culling at viewport edges)
        viewport_width = GameConfig.MAP_WIDTH
        viewport_height = GameConfig.MAP_HEIGHT

        # Render particles with full screen dimensions
        game.particle_system.render(
            sdl_renderer=renderer,
            camera_offset_x=camera_offset.x,
            camera_offset_y=camera_offset.y,
            tile_width=self.tile_manager.tile_width,
            tile_height=self.tile_manager.tile_height,
            viewport_width=viewport_width,
            viewport_height=viewport_height,
            viewport_pixel_width=screen_pixel_width,
            viewport_pixel_height=screen_pixel_height,
            origin_y=self._grid_to_pixel(0, GameConfig.STATUS_BAR_HEIGHT())[1],
        )

    def _draw_outline_box(
        self,
        renderer,
        rect: tuple[int, int, int, int],
        color: tuple[int, int, int],
        thickness: int = 1,
    ):
        """
        Draw a colored outline rectangle (not filled).

        SDL renderer's draw_rect fills, so we need to draw 4 lines to create an outline.

        Args:
            renderer: SDL renderer instance
            rect: Rectangle (x, y, width, height) in pixels
            color: RGB color tuple
            thickness: Thickness of outline in pixels
        """
        x, y, w, h = rect

        # Convert RGB to RGBA for SDL (SDL requires 4 values: R, G, B, A)
        if len(color) == 3:
            color_rgba = (*color, 255)  # Add full alpha
        else:
            color_rgba = color

        # Draw outline as 4 separate lines for each thickness level
        for i in range(thickness):
            # Set color for this line
            renderer.draw_color = color_rgba

            # Top line
            renderer.draw_line((x + i, y + i), (x + w - i - 1, y + i))
            # Bottom line
            renderer.draw_line((x + i, y + h - i - 1), (x + w - i - 1, y + h - i - 1))
            # Left line
            renderer.draw_line((x + i, y + i), (x + i, y + h - i - 1))
            # Right line
            renderer.draw_line((x + w - i - 1, y + i), (x + w - i - 1, y + h - i - 1))

        # Reset draw color to avoid affecting other rendering
        renderer.draw_color = (255, 255, 255, 255)

    def _render_targeting_cursor(self, game, camera_offset: Position):
        """Render targeting cursor for look mode or targeting mode in graphics mode."""
        # Check if either targeting mode or look mode is active
        if not game.targeting_mode and not game.look_mode:
            return

        # Aiming: white when the shot works (clear of every enemy and zone
        # colour), gray when it would fail, red when it would hit you too
        if game.look_mode:
            cursor_pos = game.look_cursor_position
            cursor_color = Colors.CYAN
        else:
            from rsp.utils.targeting import cursor_color as aim_color
            from rsp.utils.targeting import cursor_state

            cursor_pos = game.cursor_position
            cursor_color = aim_color(cursor_state(game))

        renderer = self.context.sdl_renderer

        if self._is_in_viewport(cursor_pos.x, cursor_pos.y, camera_offset):
            cursor_screen_x, cursor_screen_y = self._world_to_console(
                cursor_pos.x, cursor_pos.y, camera_offset
            )

            # Graphics mode: Render targeting cursor sprite
            texture = self.tile_manager.get_tile("targeting")
            if texture:
                tile_rect = self._get_tile_rect(cursor_screen_x, cursor_screen_y)
                # Tint based on mode (white for targeting, cyan for look)
                texture.color_mod = cursor_color
                renderer.copy(texture, dest=tile_rect)
                # Reset color_mod
                texture.color_mod = NORMAL_TINT

    def _render_targeting_zones(self, game, camera_offset: Position):
        """Show the exploit's range, and its blast area round the cursor, as light
        outlined zones under the sprites, so targets keep their own colours."""
        if not game.targeting_mode or game.look_mode:
            return
        exploit = GameData.EXPLOITS.get(game.targeting_exploit)
        if exploit is None:
            return
        cfg = self.tile_manager.tile_mappings["overlays"]["targeting"]
        game_map = game.game_map
        width, height = game_map.width, game_map.height
        known = game_map.explored_tiles | set(game.visible_tiles)

        def on_map(tiles):
            """On the map and not a wall the player knows about. Unknown tiles
            stay in: leaving their walls out would show where the walls are."""
            return {
                (x, y)
                for x, y in tiles
                if 0 <= x < width
                and 0 <= y < height
                and not ((x, y) in known and game_map.is_wall(Position(x, y)))
            }

        self._draw_zone(
            on_map(
                self._targeting_range_tiles(
                    game, game.targeting_exploit, game.player.position, exploit.range
                )
            ),
            ColorManager.get_targeting_color("range_overlay"),
            cfg["range"],
            camera_offset,
        )
        if exploit.targeting == TargetingMode.AREA:
            self._draw_zone(
                on_map(self._square(game.cursor_position, exploit.effect_radius)),
                ColorManager.get_targeting_color("area_overlay"),
                cfg["area"],
                camera_offset,
            )

    @staticmethod
    def _square(center: Position, radius: int) -> set[tuple[int, int]]:
        """Tiles within radius of center by grid distance (Chebyshev), as gameplay
        measures it: radius 1 is 3x3, radius 2 is 5x5."""
        return {
            (center.x + dx, center.y + dy)
            for dx in range(-radius, radius + 1)
            for dy in range(-radius, radius + 1)
        }

    def _targeting_range_tiles(
        self, game, exploit_key: str, center: Position, range_val: int
    ) -> set[tuple[int, int]]:
        """Tiles the exploit can reach. For System Hop, only free blind spots in
        line of sight."""
        tiles = self._square(center, range_val)
        if exploit_key != "system_hop":
            return tiles

        from rsp.utils.targeting import can_hop_to

        # Only enemies the player can see count as occupying a blind spot
        return {(x, y) for x, y in tiles if can_hop_to(game, center, Position(x, y))}

    def _draw_zone(self, tiles: set[tuple[int, int]], color, style: dict, camera_offset: Position):
        """Fill a set of map tiles lightly and outline it. style: fill and edge
        (alpha 0-1) and edge_width (fraction of the tile width)."""
        shown = [t for t in tiles if self._is_in_viewport(*t, camera_offset)]
        rects = {t: self._get_tile_rect(*self._world_to_console(*t, camera_offset)) for t in shown}
        self._fill_rects((rect, color, style["fill"]) for rect in rects.values())
        self._fill_rects(
            (strip, color, style["edge"])
            for tile, rect in rects.items()
            for strip in self._zone_edges(tile, rect, style, lambda n: n not in tiles)
        )

    @staticmethod
    def _zone_edges(tile, rect, style: dict, is_open):
        """Edge strips of a zone's tile on the sides where is_open(neighbour)."""
        width = max(1, round(rect[2] * style["edge_width"]))
        return edge_strips(rect, open_sides(tile, is_open), width)

    def _fill_rects(self, rects):
        """Fill (rect, colour, alpha 0-1) rectangles, blended over the map."""
        renderer = self.context.sdl_renderer
        old_blend_mode = renderer.draw_blend_mode
        renderer.draw_blend_mode = BlendMode.BLEND
        for rect, color, alpha in rects:
            renderer.draw_color = (*color, round(alpha * 255))
            renderer.fill_rect(rect)
        renderer.draw_blend_mode = old_blend_mode

    def _render_hover_highlight(self, game, camera_offset: Position):
        """Render hover highlight for mouse cursor in normal gameplay mode."""
        # Only show hover in normal gameplay (not in look/targeting/menus)
        if (
            game.look_mode
            or game.targeting_mode
            or game.show_inventory
            or game.show_lore_viewer
            or game.show_help
        ):
            return

        # Only show if mouse is hovering over a valid world position
        if not game.mouse_hover_world_pos:
            return

        renderer = self.context.sdl_renderer
        hover_pos = game.mouse_hover_world_pos

        if self._is_in_viewport(hover_pos.x, hover_pos.y, camera_offset):
            hover_screen_x, hover_screen_y = self._world_to_console(
                hover_pos.x, hover_pos.y, camera_offset
            )

            tile_rect = self._get_tile_rect(hover_screen_x, hover_screen_y)

            # Determine if this is a valid walkable tile
            from rsp.entities.base import PositionValidator

            known = (hover_pos.x, hover_pos.y) in game.game_map.explored_tiles or (
                hover_pos.x,
                hover_pos.y,
            ) in game.visible_tiles
            is_walkable = PositionValidator.is_basic_valid_position(hover_pos, game.game_map)

            # Color: Green for walkable tiles, Yellow for blocked tiles (walls, etc.),
            # gray on tiles the player knows nothing about, so the mouse cannot probe them
            if not known:
                highlight_color = (128, 128, 128, 180)  # Gray, semi-transparent
            elif is_walkable:
                highlight_color = (0, 255, 0, 180)  # Green, semi-transparent
            else:
                highlight_color = (255, 255, 0, 180)  # Yellow, semi-transparent

            # Draw highlight border (thicker than other overlays for visibility)
            self._draw_outline_box(renderer, tile_rect, highlight_color, thickness=3)

    def _get_pulse_intensity(self, pulse_speed: float = 2.0) -> float:
        """
        Calculate pulse intensity based on current time.

        Args:
            pulse_speed: Speed of pulsing (higher = faster). Default 2.0 Hz.

        Returns:
            Float between 0.7 and 1.0 representing brightness multiplier
        """
        if self._setting("reduced_motion"):
            return 1.0
        current_time = time.time()
        pulse_phase = (current_time * pulse_speed) % 1.0  # 0.0 to 1.0
        pulse_intensity = 0.7 + 0.3 * math.sin(pulse_phase * 2 * math.pi)
        return pulse_intensity

    def _get_rainbow_color(self) -> tuple[int, int, int]:
        """
        Calculate cyberspace color based on current time for data fragment highlighting.
        Cycles through neon cyberspace colors used in the game.

        Returns:
            RGB color tuple cycling through cyberspace neon colors
        """
        if self._setting("reduced_motion"):
            return Colors.PURE_WHITE

        # Cyberspace neon palette from game_rules.json
        cyberspace_colors = [
            ColorManager.get("data_codes", "combat_red"),
            Colors.ELECTRIC_BLUE,  # azure_blue consolidated to basic.electric_blue
            ColorManager.get("data_codes", "emerald_green"),
            ColorManager.get("data_codes", "utility_gold"),
            ColorManager.get("data_codes", "plasma_violet"),
            Colors.NEON_PINK,
        ]

        current_time = time.time()
        # Cycle through colors every 6 seconds (1 second per color)
        color_index = int(current_time) % len(cyberspace_colors)

        # Smooth transition between colors
        next_index = (color_index + 1) % len(cyberspace_colors)
        blend_factor = current_time % 1.0  # 0.0 to 1.0 within the second

        current_color = cyberspace_colors[color_index]
        next_color = cyberspace_colors[next_index]

        # Linear interpolation between colors
        r = int(current_color[0] * (1 - blend_factor) + next_color[0] * blend_factor)
        g = int(current_color[1] * (1 - blend_factor) + next_color[1] * blend_factor)
        b = int(current_color[2] * (1 - blend_factor) + next_color[2] * blend_factor)

        return (r, g, b)

    def _render_vision_overlays(self, game, camera_offset: Position, vision_range: int):
        """Fill the tiles enemies can see, drawn under the sprites. Overlapping
        cones are merged (overlay_rules.merge_vision_cones): each tile is filled
        once, in the most urgent state's colour, so cones never stack up.
        Invisibility hides the player from every enemy, so it hides every cone.
        The Admin has no cone: it sees the player anywhere, which a cone over
        every tile would only paint red (the info panel says so instead)."""
        if game.player.is_invisible():
            return
        threat_scan_active = game.game_state.threat_scan_turns > 0
        cones = []
        for enemy in game.enemies:
            if enemy.disabled_turns > 0 or enemy.type == "admin":
                continue
            # Show vision overlays for visible enemies OR if Threat Scan is active
            can_see_enemy = game.player.can_see_enemy(enemy, game.game_map)
            if not (can_see_enemy or threat_scan_active):
                continue
            color = self._get_vision_overlay_color(enemy.state)
            # Revealed only by threat scan: dimmer
            if threat_scan_active and not can_see_enemy:
                color = tuple(c // 2 for c in color)
            cones.append((vision_rank(enemy.state), color, self._enemy_vision_tiles(enemy, game)))

        tiles = merge_vision_cones(cones)
        if not tiles:
            return

        visible, game_map = game.visible_tiles, game.game_map
        self._draw_vision_cones(
            {t: cone for t, cone in tiles.items() if self._is_in_viewport(*t, camera_offset)},
            lambda t: self._get_tile_rect(*self._world_to_console(*t, camera_offset)),
            lambda t: t in visible and not game_map.is_wall(Position(*t)),
        )

    def _draw_vision_cones(self, tiles, tile_rect, is_seen_floor):
        """Draw merged cones (tile: (rank, colour)), stronger the more urgent the
        state (overlays.vision_cones), with an edge where a cone meets floor
        outside it or a less urgent cone. There is no edge at walls, which have
        their own, or at tiles the player cannot see, where the cone may go on."""
        high = self._setting("high_contrast_cones")
        key = "vision_cones_high_contrast" if high else "vision_cones"
        styles = self.tile_manager.tile_mappings["overlays"][key]
        rects = {tile: tile_rect(tile) for tile in tiles}
        self._fill_rects(
            (rects[tile], color, styles[CONE_STATES[rank]]["fill"])
            for tile, (rank, color) in tiles.items()
        )
        edges = []
        for tile, (rank, color) in tiles.items():
            style = styles[CONE_STATES[rank]]

            def is_open(neighbour, rank=rank):
                return is_seen_floor(neighbour) and (
                    neighbour not in tiles or tiles[neighbour][0] < rank
                )

            strips = self._zone_edges(tile, rects[tile], style, is_open)
            edges += [(strip, color, style["edge"]) for strip in strips]
        self._fill_rects(edges)

    def _get_vision_overlay_color(self, enemy_state: EnemyState) -> tuple[int, int, int]:
        """Get vision overlay color based on enemy state (full brightness for graphics mode)."""
        if enemy_state == EnemyState.HOSTILE:
            return ColorManager.get_enemy_state_color("hostile")
        elif enemy_state == EnemyState.ALERT:
            return ColorManager.get_enemy_state_color("alert")
        else:
            return ColorManager.get_enemy_state_color("unaware")

    def _enemy_vision_tiles(self, enemy, game) -> list[tuple[int, int]]:
        """Map tiles an enemy's vision cone covers, as TCOD FOV computes it (the
        same rule as enemy vision): only tiles the player can see, no walls, no
        blind spots unless the enemy is next to them. The enemy's own tile is
        included: cones are drawn under the sprites, so it never tints one."""
        # enemy.vision_range includes ascension bonuses (A1 scanner, A5 all enemies)
        actual_vision_range = enemy.vision_range
        game_map = game.game_map
        fov = game_map._compute_fov_cached(enemy.x, enemy.y, actual_vision_range)
        enemy_pos = Position(enemy.x, enemy.y)
        tiles = []
        for dx in range(-actual_vision_range, actual_vision_range + 1):
            for dy in range(-actual_vision_range, actual_vision_range + 1):
                world_x, world_y = enemy.x + dx, enemy.y + dy
                if not (0 <= world_x < game_map.width and 0 <= world_y < game_map.height):
                    continue
                if (world_x, world_y) not in game.visible_tiles:
                    continue
                world_pos = Position(world_x, world_y)
                if game_map.is_wall(world_pos):
                    continue
                if game_map.is_blind_spot(world_pos) and enemy_pos.grid_distance_to(world_pos) > 1:
                    continue
                if fov[world_y, world_x]:
                    tiles.append((world_x, world_y))
        return tiles

    def _draw_path_dots(self, enemy, next_positions, camera_offset: Position):
        """Dots from the enemy through its next moves (overlay_rules.path_dots)."""
        arrows = self.tile_manager.tile_mappings["overlays"]["arrows"]
        state_color = self._get_vision_overlay_color(enemy.state)
        dots = []
        previous = enemy.position
        for step, point in enumerate(next_positions):
            if self._is_in_viewport(previous.x, previous.y, camera_offset) and (
                self._is_in_viewport(point.x, point.y, camera_offset)
            ):
                start, end = (
                    self._get_tile_rect(*self._world_to_console(p.x, p.y, camera_offset))
                    for p in (previous, point)
                )
                color = arrow_color(state_color, step, arrows)
                dots += [(dot, color, 0.9) for dot in path_dots(start, end, arrows["dot"])]
            previous = point
        self._fill_rects(dots)

    @staticmethod
    def _known_pickup_at(game, point: Position) -> bool:
        """A pickup, node or gateway on a tile the player has seen."""
        key = (point.x, point.y)
        game_map = game.game_map
        if key not in game_map.explored_tiles and key not in game.visible_tiles:
            return False
        stores = (
            game_map.code_hacks,
            game_map.exploit_pickups,
            game_map.permanent_upgrades,
            game_map.story_fragments,
            game_map.cpu_recovery_nodes,
            game_map.cooling_nodes,
            game_map.ghost_nodes,
        )
        return any(key in store for store in stores) or game_map.gateway == point

    def _render_movement_prediction(self, game, camera_offset: Position, vision_range: int):
        """Render next 3 predicted moves for all moving enemies using directional arrow sprites."""
        renderer = self.context.sdl_renderer

        for enemy in game.enemies:
            # Skip disabled enemies - they can't move
            if enemy.disabled_turns > 0:
                continue

            can_see_enemy = game.player.can_see_enemy(enemy, game.game_map)

            # Show movement intentions for all visible enemies
            if can_see_enemy:
                next_positions = game.get_enemy_next_positions(enemy, 3)

                # Use enemy's current position as the "from" position for the first arrow
                prev_pos = enemy.position
                self._draw_path_dots(enemy, next_positions, camera_offset)

                for i, point in enumerate(next_positions):
                    # Skip rendering arrow if there's a character (player or enemy) at this position
                    # Don't draw arrows over the player or other enemies
                    player_at_point = game.player.position == point
                    enemy_at_point = any(e.position == point for e in game.enemies)

                    if player_at_point or enemy_at_point:
                        prev_pos = point  # Update prev_pos for next iteration
                        continue

                    if self._is_in_viewport(point.x, point.y, camera_offset):
                        screen_x, screen_y = self._world_to_console(point.x, point.y, camera_offset)

                        # Get directional arrow sprite (tintable)
                        texture = self.tile_manager.get_tile("arrow")
                        if texture:
                            # Smaller than a tile and fading with each step ahead,
                            # so the enemy stays the focus (overlays.arrows). On a
                            # pickup or node it shrinks into the top left corner,
                            # so what lies there can still be told apart.
                            arrows = self.tile_manager.tile_mappings["overlays"]["arrows"]
                            if self._known_pickup_at(game, point):
                                tile_rect = corner_arrow_rect(
                                    self._get_tile_rect(screen_x, screen_y), arrows["on_pickup"]
                                )
                            else:
                                tile_rect = arrow_rect(
                                    self._get_tile_rect(screen_x, screen_y),
                                    arrow_step(i, arrows["scale"]),
                                )

                            # Calculate rotation angle from previous position to this position
                            angle = prev_pos.angle_to(point)

                            # State colour only: enemy.get_color() also mixes in red
                            # for damage, which would misreport the state.
                            state_color = self._get_vision_overlay_color(enemy.state)
                            texture.color_mod = arrow_color(state_color, i, arrows)

                            # Render with rotation
                            renderer.copy(texture, dest=tile_rect, angle=angle)

                            # Reset color_mod
                            texture.color_mod = NORMAL_TINT
                        else:
                            logging.warning("_render_movement_prediction: arrow texture not found!")

                    # Update prev_pos for next arrow
                    prev_pos = point
