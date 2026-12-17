#!/usr/bin/env python3
"""
Graphics Preview Menu - Interactive sprite variant explorer

Opens on the sprites the game uses now, drawn by the game renderer's own code
(halos, vision cones, arrows), so the preview cannot drift from the game. The
older numbered variants in graphics/ can be cycled through for comparison.
"""

import glob
import json
import logging
import os
import re
import time
from collections import defaultdict

import tcod

from rsp.core.config import GameConfig, GameSettings
from rsp.core.data_loading import DataLoader
from rsp.entities.base import Colors, EnemyState, ensure_color_tuple
from rsp.input.actions import InputAction, InputContext
from rsp.input.base import BaseInputHandler
from rsp.rendering.coordinates import CoordinateHelpers
from rsp.rendering.graphics import GraphicsMapRenderer
from rsp.rendering.overlay_rules import arrow_color, arrow_rect, arrow_step, halo_tint, vision_rank
from rsp.rendering.state_markers import CODE_HACK_COLORS, marker_kind
from rsp.rendering.terrain_tiles import blind_join_key, wall_join_key
from rsp.rendering.tiles import TileManager
from rsp.ui.common import render_char_safe
from rsp.ui.help_hints import get_graphics_preview_instructions

# Variant number of the sprite the game uses now (graphics_tiles.json); the old
# numbered files keep their own numbers, from 1.
LIVE = 0

# (category, key of the numbered files, name in graphics_tiles.json, shown name)
ENTITIES = [
    ("terrain", "floor", "floor", "Floor"),
    ("terrain", "wall", "wall", "Wall"),
    ("terrain", "blind_spot", "blind_spot", "Blind Spot"),
    ("player", "player", "player", "Player"),
    ("enemy", "scanner", "Scanner", "Scanner"),
    ("enemy", "patrol", "Patrol", "Patrol"),
    ("enemy", "bot", "Bot", "Bot"),
    ("enemy", "hunter", "Hunter", "Hunter"),
    ("enemy", "virus", "Virus", "Virus"),
    ("enemy", "inhibitor", "Inhibitor", "Inhibitor"),
    ("enemy", "firewall", "Firewall", "Firewall"),
    ("enemy", "avatar", "Admin Avatar", "Admin Avatar"),
    ("item", "codehack", "codehack", "Code Hack"),
    ("item", "exploit", "exploit", "Exploit"),
    ("item", "coolingnode", "cooling_node", "Cooling Node"),
    ("item", "coolingupgrade", "cooling_upgrade", "Cooling Upgrade"),
    ("item", "cpunode", "cpu_node", "CPU Node"),
    ("item", "cpuupgrade", "cpu_upgrade", "CPU Upgrade"),
    ("item", "ramupgrade", "ram_upgrade", "RAM Upgrade"),
    ("item", "ghostnode", "ghost_node", "Ghost Node"),
    ("special", "gateway", "gateway", "Gateway"),
    ("special", "storyfragment", "story_fragment", "Data Fragment"),
    ("special", "movementprediction", "arrow", "Arrow"),
    ("special", "targeting", "targeting", "Targeting"),
]
LIVE_NAMES = {key: live for _, key, live, _ in ENTITIES}

# The alert states Space cycles the preview's enemies through.
ALERT_STATES = [EnemyState.UNAWARE, EnemyState.ALERT, EnemyState.HOSTILE]

# Preview room, in tiles: walls round the edge, everything else inside.
MAP_WIDTH, MAP_HEIGHT = 16, 10
BLIND_SPOTS = {(x, y) for x in (9, 10, 11) for y in (1, 2, 3)}
SPRITES = {
    "scanner": (1, 1),
    "patrol": (3, 1),
    "bot": (5, 1),
    "hunter": (7, 1),
    "virus": (1, 3),
    "inhibitor": (3, 3),
    "firewall": (5, 3),
    "avatar": (7, 3),
    "ghostnode": (10, 2),
    "coolingnode": (1, 5),
    "coolingupgrade": (3, 5),
    "cpunode": (5, 5),
    "cpuupgrade": (7, 5),
    "ramupgrade": (1, 7),
    "gateway": (3, 7),
    "storyfragment": (5, 7),
}
CODEHACKS = [(x, y) for y in (1, 2, 3) for x in (13, 14)]
EXPLOITS = [(x, y) for y in (4, 5) for x in (13, 14)]
# Combat scene: a scanner walks left toward the player.
COMBAT_PLAYER, COMBAT_TARGET, COMBAT_ENEMY = (9, 7), (9, 6), (13, 7)
COMBAT_ARROWS = [(12, 7), (11, 7), (10, 7)]
COMBAT_CONE = [(x, y) for x in range(8, 15) for y in (6, 7, 8)]


def _is_wall(x: int, y: int) -> bool:
    return not (0 < x < MAP_WIDTH - 1 and 0 < y < MAP_HEIGHT - 1)


class GraphicsPreviewMenu(BaseInputHandler):
    """Interactive graphics preview and variant selector."""

    def __init__(self, context, settings: GameSettings, tile_manager: TileManager):
        """
        Initialize Graphics Preview menu.

        Args:
            context: TCOD context for rendering
            settings: Game settings instance
            tile_manager: Tile manager for loading graphics
        """
        # Initialize BaseInputHandler (creates InputMapper and GamepadHandler)
        super().__init__(game=None, renderer=None)

        self.context = context
        self.settings = settings  # Store settings for graphics_mode checks
        self.tile_manager = tile_manager

        # Scan available graphics and organize by entity type
        self.entity_types = []  # List of (category, entity_name, display_name)
        self.variants = {}  # Dict: entity_key -> list of variant numbers
        self.selected_variants = {}  # Dict: entity_key -> selected variant number

        # Current selection state
        self.current_entity_index = 0  # Which entity type is selected
        self.selected_option = 0  # Current selected option index

        # Texture cache for loaded variants (key: "entityname_variantnum" -> texture)
        self.texture_cache = {}

        # Load color configurations from game_rules.json
        self.codehack_colors = []
        self.exploit_colors = []
        self._load_color_config()

        # Which of ALERT_STATES the enemies show (Space cycles)
        self.alert_color_index = 0

        # The game's own drawing code, shared so the preview matches the game
        self.game_renderer = GraphicsMapRenderer(
            tile_manager=tile_manager, context=context, settings=settings
        )

        # Load available graphics
        self._scan_available_graphics()

        # Preview map layout (simple grid showing all elements)
        self._setup_preview_layout()

    def _load_color_config(self):
        """Load color configurations from game_rules.json."""
        try:
            with open("game_rules.json", encoding="utf-8") as f:
                rules = json.load(f)

            # Load codehack colors (data_codes)
            data_codes = rules.get("colors", {}).get("data_codes", {})
            self.codehack_colors = [
                tuple(data_codes.get("crimson", [220, 20, 60])),
                tuple(data_codes.get("cyan", [0, 255, 255])),
                tuple(data_codes.get("emerald", [50, 205, 50])),
                tuple(data_codes.get("golden", [255, 215, 0])),
                tuple(data_codes.get("violet", [138, 43, 226])),
                tuple(data_codes.get("silver", [192, 192, 192])),
            ]

            # Load exploit colors
            exploits = rules.get("colors", {}).get("exploits", {})
            # Get all 4 unique exploit colors, then repeat 2 for the 2x3 grid
            self.exploit_colors = [
                tuple(exploits.get("stealth", [138, 43, 226])),
                tuple(exploits.get("combat", [220, 20, 60])),
                tuple(exploits.get("utility", [255, 215, 0])),
                tuple(exploits.get("emergency", [255, 120, 20])),
                tuple(exploits.get("stealth", [138, 43, 226])),  # Repeat
                tuple(exploits.get("combat", [220, 20, 60])),  # Repeat
            ]

            logging.info(
                f"Loaded {len(self.codehack_colors)} codehack colors and {len(self.exploit_colors)} exploit colors"
            )

        except Exception as e:
            logging.error(f"Failed to load color config from game_rules.json: {e}")
            # Fallback to default colors from preview_demo
            config = DataLoader.load_config()
            preview_demo = config.get("colors", {}).get("preview_demo", {})
            entity_colors_data = preview_demo.get("entity_colors", [])
            exploit_colors_data = preview_demo.get("exploit_colors", [])
            self.codehack_colors = (
                [ensure_color_tuple(c) for c in entity_colors_data]
                if entity_colors_data
                else [
                    (220, 20, 60),
                    (0, 255, 255),
                    (50, 205, 50),
                    (255, 215, 0),
                    (138, 43, 226),
                    (192, 192, 192),
                ]
            )
            self.exploit_colors = (
                [ensure_color_tuple(c) for c in exploit_colors_data]
                if exploit_colors_data
                else [
                    (138, 43, 226),
                    (220, 20, 60),
                    (255, 215, 0),
                    (255, 120, 20),
                    (138, 43, 226),
                    (220, 20, 60),
                ]
            )

    def _scan_available_graphics(self):
        """List every entity with the sprite the game uses (LIVE) first, then any
        numbered variants found in the graphics directory."""
        numbered = defaultdict(list)
        for filepath in glob.glob(os.path.join(self.tile_manager.graphics_dir, "*.png")):
            match = re.match(r"^([a-z_]+)(\d+)\.png$", os.path.basename(filepath))
            if match:
                numbered[match.group(1)].append(int(match.group(2)))

        for category, key, _, display_name in ENTITIES:
            self.entity_types.append((category, key, display_name))
            self.variants[key] = [LIVE] + sorted(numbered[key])
            self.selected_variants[key] = LIVE

        logging.info(f"Graphics Preview: Found {len(self.entity_types)} entity types")

    def variant_file(self, entity_key: str) -> str:
        """File of the selected variant, relative to the graphics directory."""
        variant = self.selected_variants[entity_key]
        if variant == LIVE:
            return self.tile_manager._get_sprite_filename(LIVE_NAMES[entity_key])
        return f"{entity_key}{variant:02d}.png"

    def _setup_preview_layout(self):
        """Place the preview on the left (the entity list starts at x=50), in
        console cells. The room is scaled to fit inside (preview_tile_size)."""
        self.preview_width = 44
        self.preview_height = 32
        self.preview_offset_x = 3
        self.preview_offset_y = 8  # Below the file name and graphics mode note

    def _preview_area(self) -> tuple[float, float, float, float]:
        """Pixel rect (x, y, width, height) of the console's transparent area."""
        window_w, window_h = self.context.sdl_window.size
        cell_w = window_w / GameConfig.SCREEN_WIDTH
        cell_h = window_h / GameConfig.SCREEN_HEIGHT
        return (
            self.preview_offset_x * cell_w,
            self.preview_offset_y * cell_h,
            self.preview_width * cell_w,
            self.preview_height * cell_h,
        )

    def preview_tile_size(self) -> int:
        """Pixels per preview tile: the game's tile size, or smaller if the whole
        room would not fit the preview area."""
        _, _, width, height = self._preview_area()
        return min(self.tile_manager.tile_width, int(width // MAP_WIDTH), int(height // MAP_HEIGHT))

    def render(self, console: tcod.console.Console) -> None:
        """Render the graphics preview screen."""
        # Clear console properly based on graphics mode
        if self.settings.graphics_mode == "graphics":
            # Graphics mode: make entire screen black with left side transparent for preview
            # Clear console and set black background using numpy (fast batch operation)
            console.clear()
            console.rgba["bg"][:, :] = (0, 0, 0, 255)

            # Then make preview area transparent so SDL graphics show through
            CoordinateHelpers.set_alpha_region(
                console,
                x=self.preview_offset_x,
                y=self.preview_offset_y,
                width=self.preview_width,
                height=self.preview_height,
                alpha=0,
            )
        else:
            # Glyph mode: just clear to black
            console.clear()

        # Title
        title = "GRAPHICS PREVIEW - VARIANT EXPLORER"
        render_char_safe(
            console, GameConfig.SCREEN_WIDTH // 2 - len(title) // 2, 1, title, fg=Colors.CYAN
        )

        # Current selection info (no arrows here - arrows are next to each entity in list)
        if self.entity_types:
            category, entity_key, display_name = self.entity_types[self.current_entity_index]
            current_variant = self.selected_variants[entity_key]
            total_variants = len(self.variants[entity_key])
            variant_index = self.variants[entity_key].index(current_variant) + 1

            info_text = f"Selected: {display_name} - Variant {variant_index}/{total_variants}"
            render_char_safe(console, 4, 2, info_text, fg=Colors.YELLOW)

            file_text = f"File: {self.variant_file(entity_key)}"
            if current_variant == LIVE:
                file_text += " (in game)"
            render_char_safe(console, 4, 3, file_text, fg=Colors.LIGHT_GRAY)

        # Note about graphics mode (moved down to accommodate file text)
        if self.settings.graphics_mode == "graphics":
            note = "Graphics rendering on preview map"
            render_char_safe(console, 4, 5, note, fg=Colors.GREEN)
        else:
            note = "Enable Graphics Mode in Settings to see preview"
            render_char_safe(console, 4, 5, note, fg=Colors.RED)

        # Render entity list (sidebar)
        self._render_entity_list(console)

        # Instructions - device-aware
        instructions = get_graphics_preview_instructions()
        render_char_safe(console, 2, GameConfig.SCREEN_HEIGHT - 2, instructions, fg=Colors.CYAN)

    def _render_preview_map(self, console: tcod.console.Console):
        """Render the preview map showing all selected graphics."""
        # Only render in graphics mode
        if self.settings.graphics_mode != "graphics":
            # Show message in glyph mode
            msg = "Graphics Preview requires Graphics Mode"
            render_char_safe(
                console, self.preview_offset_x, self.preview_offset_y + 5, msg, fg=Colors.RED
            )
            msg2 = "Enable Graphics Mode in Settings"
            render_char_safe(
                console,
                self.preview_offset_x,
                self.preview_offset_y + 6,
                msg2,
                fg=Colors.LIGHT_GRAY,
            )
            return

        renderer = self.context.sdl_renderer
        if not renderer:
            return

        area_x, area_y, area_w, area_h = self._preview_area()
        size = self.preview_tile_size()
        left = int(area_x + (area_w - size * MAP_WIDTH) / 2)
        top = int(area_y + (area_h - size * MAP_HEIGHT) / 2)

        def rect(pos):
            return (left + pos[0] * size, top + pos[1] * size, size, size)

        state = ALERT_STATES[self.alert_color_index]
        state_color = self.game_renderer._get_vision_overlay_color(state)
        tint = halo_tint(state, 0, self.game_renderer._enemy_state_colors())
        pickup = tuple(self.tile_manager.tile_mappings["glow"]["pickup_tint"])
        enemies = {key for category, key, _ in self.entity_types if category == "enemy"}

        # Terrain, then the combat scene's vision cone, then every sprite: the
        # game's layer order.
        for y in range(MAP_HEIGHT):
            for x in range(MAP_WIDTH):
                texture = self._terrain_texture(x, y)
                if texture:
                    renderer.copy(texture, dest=rect((x, y)))
        self.game_renderer._draw_vision_cones(
            {pos: (vision_rank(state), state_color) for pos in COMBAT_CONE},
            rect,
            lambda pos: not _is_wall(*pos),
        )

        self.game_renderer._draw_player_ring(renderer, rect(COMBAT_PLAYER))

        for key, pos in SPRITES.items():
            if key in enemies:
                self._draw_sprite(renderer, key, pos, rect(pos), halo=tint)
            else:
                halo = None if key == "gateway" else pickup
                self._draw_sprite(renderer, key, pos, rect(pos), halo=halo)
        for pos, color, name in zip(
            CODEHACKS, self.codehack_colors, CODE_HACK_COLORS, strict=False
        ):
            self._draw_sprite(renderer, "codehack", pos, rect(pos), tint=color, halo=pickup)
            self.game_renderer._draw_code_pips(renderer, name, rect(pos))
        for pos, color in zip(EXPLOITS, self.exploit_colors, strict=False):
            self._draw_sprite(renderer, "exploit", pos, rect(pos), tint=color, halo=pickup)

        self._draw_sprite(renderer, "scanner", COMBAT_ENEMY, rect(COMBAT_ENEMY), halo=tint)
        self._draw_sprite(renderer, "player", COMBAT_PLAYER, rect(COMBAT_PLAYER))
        marker = marker_kind(state, 0)
        if marker:
            for pos in [pos for key, pos in SPRITES.items() if key in enemies] + [COMBAT_ENEMY]:
                self.game_renderer._draw_state_marker(renderer, marker, rect(pos))

        # The data fragment's rainbow box, as in the game
        if "storyfragment" in self.selected_variants:
            pulse = self.game_renderer._get_pulse_intensity(pulse_speed=1.34)
            color = tuple(int(c * pulse) for c in self.game_renderer._get_rainbow_color())
            self.game_renderer._draw_outline_box(
                renderer, rect(SPRITES["storyfragment"]), color, thickness=2
            )

        self._draw_arrows(renderer, [rect(pos) for pos in COMBAT_ARROWS], state_color)
        cursor = self._get_variant_texture("targeting")
        if cursor:
            self._copy_tinted(renderer, cursor, rect(COMBAT_TARGET))

    def _terrain_texture(self, x: int, y: int):
        """Terrain at a preview tile. The live set joins walls and blind spots to
        their neighbours and varies the floor, as the game does."""
        if _is_wall(x, y):
            if self.selected_variants["wall"] == LIVE:
                return self.tile_manager.get_wall_tile(wall_join_key(x, y, _is_wall))
            return self._get_variant_texture("wall")
        if (x, y) in BLIND_SPOTS:
            if self.selected_variants["blind_spot"] == LIVE:
                key = blind_join_key(x, y, lambda nx, ny: (nx, ny) in BLIND_SPOTS, _is_wall)
                return self.tile_manager.get_blind_tile(key)
            return self._get_variant_texture("blind_spot")
        if self.selected_variants["floor"] == LIVE:
            return self.tile_manager.get_floor_tile(x, y)
        return self._get_variant_texture("floor")

    def _draw_sprite(self, renderer, entity_key: str, pos, rect, tint=None, halo=None):
        """A sprite over its halo. tint colours a white sprite; halo colours its
        halo (an enemy's alert state, the pale one of pickups)."""
        texture = self._get_variant_texture(entity_key, pos)
        if not texture:
            return
        glow = self._get_variant_glow(entity_key, white=tint is not None or halo is not None)
        self.game_renderer._draw_glow_texture(renderer, glow, rect, *pos, halo or tint)
        self._copy_tinted(renderer, texture, rect, tint)

    @staticmethod
    def _copy_tinted(renderer, texture, rect, tint=None, angle: float = 0):
        """Draw a texture in a tint, leaving its own tint as it was."""
        if tint is not None:
            texture.color_mod = tint
        renderer.copy(texture, dest=rect, angle=angle)
        if tint is not None:
            texture.color_mod = Colors.PURE_WHITE

    def _draw_arrows(self, renderer, rects, color):
        """Movement-prediction arrows pointing left, sized and faded as in the game."""
        texture = self._get_variant_texture("movementprediction")
        if not texture:
            return
        arrows = self.tile_manager.tile_mappings["overlays"]["arrows"]
        # The live arrow points right and is turned to face the move.
        angle = 180 if self.selected_variants["movementprediction"] == LIVE else 0
        for step, rect in enumerate(rects):
            self._copy_tinted(
                renderer,
                texture,
                arrow_rect(rect, arrow_step(step, arrows["scale"])),
                arrow_color(color, step, arrows),
                angle,
            )

    def _get_variant_texture(
        self, entity_key: str, pos: tuple[int, int] = (0, 0)
    ) -> tcod.sdl.render.Texture | None:
        """Texture of the selected variant: the game's own (with its idle frames),
        or a numbered file, loaded once."""
        if entity_key not in self.selected_variants:
            return None
        if self.selected_variants[entity_key] == LIVE:
            if self.settings.reduced_motion:
                return self.tile_manager.get_tile(LIVE_NAMES[entity_key])
            return self.tile_manager.get_animated_tile(LIVE_NAMES[entity_key], time.time(), *pos)
        filename = self.variant_file(entity_key)
        if filename not in self.texture_cache:
            tm = self.tile_manager
            pixels = tm._load_pixels(filename, tm.tile_width, tm.tile_height)
            self.texture_cache[filename] = tm._upload(pixels)
        return self.texture_cache[filename]

    def _get_variant_glow(self, entity_key: str, white: bool):
        """Halo of the selected variant, in its own colour or white for a tint."""
        if self.selected_variants[entity_key] == LIVE:
            return self.tile_manager.get_glow(LIVE_NAMES[entity_key], white=white)
        filename = self.variant_file(entity_key)
        cache_key = f"glow#{filename}#{white}"
        if cache_key not in self.texture_cache:
            tm = self.tile_manager
            texture = tm._upload(tm.file_glow_pixels(filename, white))
            if texture is not None:
                texture.blend_mode = tcod.sdl.render.BlendMode.ADD
            self.texture_cache[cache_key] = texture
        return self.texture_cache[cache_key]

    def _render_entity_list(self, console: tcod.console.Console):
        """Render the sidebar list of all entity types with < > arrows for variant cycling."""
        # Position list on far right side (moved further right to avoid graphics overlap)
        list_x = GameConfig.SCREEN_WIDTH - 30
        list_y = 4

        # Header
        render_char_safe(console, list_x, list_y - 1, "ENTITY TYPES:", fg=Colors.CYAN)

        # Render list (with scrolling if needed)
        visible_count = 25  # Max visible items
        total_entities = len(self.entity_types)

        # Only scroll if there are more entities than fit on screen
        if total_entities <= visible_count:
            scroll_offset = 0  # No scrolling needed
        else:
            # Keep selected item in view, with 5-item buffer from bottom
            scroll_offset = max(
                0,
                min(
                    self.current_entity_index - visible_count + 6,  # Don't scroll past selected
                    total_entities - visible_count,  # Don't scroll past end
                ),
            )

        # Initialize arrow regions storage if not exists
        if not hasattr(self, "entity_arrow_regions"):
            self.entity_arrow_regions = []
        self.entity_arrow_regions = []  # Clear and rebuild each frame

        for i in range(visible_count):
            entity_index = scroll_offset + i
            if entity_index >= len(self.entity_types):
                break

            category, entity_key, display_name = self.entity_types[entity_index]
            is_selected = entity_index == self.current_entity_index

            # Color coding by category
            if is_selected:
                color = Colors.YELLOW
                prefix = "> "
            else:
                if category == "terrain":
                    color = Colors.LIGHT_GRAY
                elif category == "player":
                    color = Colors.CYAN
                elif category == "enemy":
                    color = Colors.RED
                elif category == "item":
                    color = Colors.GREEN
                elif category == "special":
                    color = Colors.ELECTRIC_PURPLE
                else:
                    color = Colors.WHITE
                prefix = "  "

            # Show variant count with < > arrows
            variant_count = len(self.variants[entity_key])
            current_variant = self.selected_variants[entity_key]
            variant_index = self.variants[entity_key].index(current_variant) + 1

            # Render entity name
            name_text = f"{prefix}{display_name}"
            render_char_safe(console, list_x, list_y + i, name_text, fg=color)

            # Render < > arrows with variant info after name
            arrows_x = list_x + len(name_text) + 1

            # Check if hovering over arrows for this entity
            hover_left = hasattr(self, "_hover_entity_arrow") and self._hover_entity_arrow == (
                entity_index,
                "left",
            )
            hover_right = hasattr(self, "_hover_entity_arrow") and self._hover_entity_arrow == (
                entity_index,
                "right",
            )

            left_color = Colors.CYAN if hover_left else Colors.WHITE
            right_color = Colors.CYAN if hover_right else Colors.WHITE

            # Render left arrow
            render_char_safe(console, arrows_x, list_y + i, "<", fg=left_color)
            # Render middle part
            render_char_safe(
                console, arrows_x + 2, list_y + i, f"{variant_index}/{variant_count}", fg=color
            )
            # Render right arrow
            right_arrow_x = arrows_x + 2 + len(f"{variant_index}/{variant_count}") + 1
            render_char_safe(console, right_arrow_x, list_y + i, ">", fg=right_color)

            # Store click regions for mouse detection
            # Left arrow: just the '<' character
            left_region = {
                "entity_index": entity_index,
                "entity_key": entity_key,  # Store for debugging
                "direction": "left",
                "x": arrows_x,
                "y": list_y + i,
                "width": 1,
            }
            self.entity_arrow_regions.append(left_region)

            # Right arrow: just the '>' character
            right_region = {
                "entity_index": entity_index,
                "entity_key": entity_key,  # Store for debugging
                "direction": "right",
                "x": right_arrow_x,
                "y": list_y + i,
                "width": 1,
            }
            self.entity_arrow_regions.append(right_region)

    def get_context(self) -> InputContext:
        """Get current input context for this menu."""
        return InputContext.GRAPHICS_PREVIEW

    def get_default_return(self) -> str:
        """Graphics preview returns empty string by default."""
        return ""

    def execute_action(self, action: InputAction) -> str:
        """Execute an InputAction and return menu command."""
        if not self.entity_types:
            # No entities loaded, exit on any action
            return "exit"

        # Navigation (up/down for entity selection)
        if action in (InputAction.NAVIGATE_UP, InputAction.MOVE_NORTH):
            self.current_entity_index = (self.current_entity_index - 1) % len(self.entity_types)
            return ""
        elif action in (InputAction.NAVIGATE_DOWN, InputAction.MOVE_SOUTH):
            self.current_entity_index = (self.current_entity_index + 1) % len(self.entity_types)
            return ""

        # Variant cycling (left/right for changing variants)
        elif action in (InputAction.MOVE_WEST, InputAction.NAVIGATE_LEFT):
            self._cycle_variant(-1)
            return ""
        elif action in (InputAction.MOVE_EAST, InputAction.NAVIGATE_RIGHT):
            self._cycle_variant(1)
            return ""

        # Space/X button - cycle the enemies' alert state (Space is mapped to WAIT)
        elif action == InputAction.WAIT:
            self.alert_color_index = (self.alert_color_index + 1) % len(ALERT_STATES)
            return ""

        # Exit (ESC or gamepad back button)
        elif action == InputAction.CANCEL:
            return "exit"

        return ""

    def handle_mouse_motion(self, event) -> str:
        """Handle mouse motion - highlight arrows on hover."""
        # MenuMouseHandler.convert_to_tile_coords() sets event.tile with console coordinates
        if not hasattr(event, "tile") or event.tile is None:
            return ""

        tile_x = int(event.tile.x)
        tile_y = int(event.tile.y)

        # Reset hover state
        self._hover_entity_arrow = None

        # Check if hovering over any entity arrow
        if hasattr(self, "entity_arrow_regions"):
            for region in self.entity_arrow_regions:
                if tile_y == region["y"] and region["x"] <= tile_x < region["x"] + region["width"]:
                    self._hover_entity_arrow = (region["entity_index"], region["direction"])
                    return ""

        return ""

    def handle_left_click(self, event) -> str:
        """Handle left mouse click - cycle variants when clicking arrows."""
        # After manual coordinate conversion, coordinates are in event.tile
        if not hasattr(event, "tile") or event.tile is None:
            return ""

        tile_x = int(event.tile.x)
        tile_y = int(event.tile.y)

        # Check if clicking any entity arrow
        if hasattr(self, "entity_arrow_regions"):
            for region in self.entity_arrow_regions:
                if tile_y == region["y"] and region["x"] <= tile_x < region["x"] + region["width"]:
                    # Cycle variant for this specific entity
                    entity_index = region["entity_index"]
                    direction = -1 if region["direction"] == "left" else 1

                    # Get entity key and cycle its variant
                    category, entity_key, display_name = self.entity_types[entity_index]
                    variants = self.variants[entity_key]
                    if not variants:
                        return ""
                    current_variant = self.selected_variants[entity_key]
                    try:
                        current_index = variants.index(current_variant)
                    except ValueError:
                        current_index = 0
                    new_index = (current_index + direction) % len(variants)
                    self.selected_variants[entity_key] = variants[new_index]

                    logging.info(
                        f"Graphics Preview: Cycled {display_name} variant from {current_variant} to {variants[new_index]} via mouse"
                    )

                    return ""

        # Left-click on empty space does nothing
        return ""

    def handle_right_click(self, event) -> str:
        """Handle right mouse click - exit menu."""
        return "exit"

    def navigate_up(self):
        """Navigate to previous entity type."""
        if self.entity_types:
            self.current_entity_index = (self.current_entity_index - 1) % len(self.entity_types)

    def navigate_down(self):
        """Navigate to next entity type."""
        if self.entity_types:
            self.current_entity_index = (self.current_entity_index + 1) % len(self.entity_types)

    def cycle_variant_left(self):
        """Cycle variant left (previous variant)."""
        self._cycle_variant(-1)

    def cycle_variant_right(self):
        """Cycle variant right (next variant)."""
        self._cycle_variant(1)

    def _cycle_variant(self, direction: int):
        """Cycle the variant for currently selected entity."""
        if not self.entity_types:
            return

        category, entity_key, display_name = self.entity_types[self.current_entity_index]
        variants = self.variants[entity_key]
        if not variants:
            return
        current_variant = self.selected_variants[entity_key]

        try:
            current_index = variants.index(current_variant)
        except ValueError:
            current_index = 0
        new_index = (current_index + direction) % len(variants)

        self.selected_variants[entity_key] = variants[new_index]

    def export_selections(self, output_file: str = "logs/graphic-preview.log"):
        """Export currently selected variants to a log file."""
        try:
            with open(output_file, "w", encoding="utf-8") as f:
                f.write("Graphics Preview - Selected Variants\n")
                f.write("=" * 50 + "\n\n")

                # Group by category
                categories = [
                    ("terrain", "TERRAIN"),
                    ("player", "PLAYER"),
                    ("enemy", "ENEMIES"),
                    ("item", "ITEMS"),
                    ("special", "SPECIAL"),
                ]

                for category_key, category_name in categories:
                    items_in_category = [
                        (entity_key, display_name)
                        for cat, entity_key, display_name in self.entity_types
                        if cat == category_key
                    ]

                    if items_in_category:
                        f.write(f"{category_name}:\n")
                        f.write("-" * 30 + "\n")

                        for entity_key, display_name in items_in_category:
                            filename = self.variant_file(entity_key)
                            f.write(f"  {display_name:20s} -> {filename}\n")

                        f.write("\n")

                f.write("\n")
                f.write("To use these variants, update graphics_tiles.json\n")
                f.write("with the corresponding filenames.\n")

            logging.info(f"Exported graphics selections to {output_file}")

        except Exception as e:
            logging.error(f"Failed to export graphics selections: {e}")
