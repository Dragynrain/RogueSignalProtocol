#!/usr/bin/env python3
"""
Rogue Signal Protocol - Graphical Help Menu

Graphics-mode help screen with sprite visualization and paginated layout.
Displays enemy sprites, item sprites alongside descriptions using SDL rendering.
Uses same sprite scale as in-game for consistency. Supports page navigation.
"""

import logging
import textwrap

import tcod

from rsp.core.config import GameConfig
from rsp.entities.base import Colors
from rsp.input.actions import InputAction, InputContext
from rsp.input.base import BaseInputHandler
from rsp.rendering.coordinates import CoordinateHelpers
from rsp.rendering.state_markers import CODE_HACK_COLORS
from rsp.ui.common import render_char_safe
from rsp.ui.help_content import HelpContent
from rsp.ui.help_hints import get_help_screen_help
from rsp.ui.screen_utils import ScreenRenderingUtils
from rsp.utils.colors import ColorManager

# Pixels between a sprite and the text it stands left of
SPRITE_TEXT_GAP = 6


class GraphicalHelpMenu(BaseInputHandler):
    """
    Refactored graphics-mode help menu using centralized content.

    Uses HelpContent for all data and Screen Rendering Utils for layout calculations.
    Renders sprites via SDL layer, text via console overlay with transparency.
    """

    def __init__(self, context, tile_manager):
        """Initialize graphical help menu."""
        # Initialize BaseInputHandler (creates InputMapper and GamepadHandler)
        super().__init__(game=None, renderer=None)

        self.context = context
        self.tile_manager = tile_manager

        if self.tile_manager is None:
            raise ValueError("GraphicalHelpMenu requires a valid TileManager instance")

        self.current_page = 0
        self._load_colors()
        self.pages = []
        self.pages_built = False

    def _load_colors(self):
        """Load enemy and UI colors from game config."""
        self.ENEMY_UNAWARE = ColorManager.get_enemy_state_color("unaware")
        self.ENEMY_ALERT = ColorManager.get_enemy_state_color("alert")
        self.ENEMY_HOSTILE = ColorManager.get_enemy_state_color("hostile")
        self.NEON_PINK = Colors.NEON_PINK

    def _build_pages(self):
        """Build all help pages with content."""
        if self.pages_built:
            return

        self.pages = [
            self._build_page_1(),  # Objectives & Mechanics
            self._build_page_2(),  # Items & Enemies
            self._build_map_page(),  # Cones, badges, halos, arrows
            self._build_page_3(),  # Exploits & Status Effects
            self._build_page_4(),  # Gamepad Controls
        ]

        self.pages_built = True

    def _build_page_1(self) -> dict:
        """Page 1/3: MAP SYMBOLS, Objectives, Mechanics, Controls with sprites."""
        utils = ScreenRenderingUtils

        text_lines = []

        # Start with MAP SYMBOLS at top
        y = 4  # Start at y=4 to add blank line above
        heading = "MAP SYMBOLS:"
        text_lines.append((utils.center_x(heading), y, heading, Colors.CYAN))

        # Two rows of three symbols. Each label and its sprite share a centre column.
        rows = [
            [
                ("player", "Player", Colors.WHITE, "(you)", Colors.LIGHT_GRAY),
                ("floor", "Floor", Colors.LIGHT_GRAY, "Walkable", Colors.LIGHT_GRAY),
                ("wall", "Wall", Colors.WHITE, "Blocking", Colors.LIGHT_GRAY),
            ],
            [
                ("blind_spot", "Blind Spot", Colors.ELECTRIC_PURPLE, "Hide & +10!", Colors.YELLOW),
                ("gateway", "Gateway", Colors.CYAN, "Exit", Colors.LIGHT_GRAY),
                ("story_fragment", "Data Fragment", Colors.CYAN, "Story", Colors.LIGHT_GRAY),
            ],
        ]
        sprites = []
        for label_y, row in zip((y + 2, y + 8), rows, strict=True):
            for column, (sprite, name, color, note, note_color) in zip(
                (21, 40, 59), row, strict=True
            ):
                text_lines.append((column - len(name) // 2, label_y, name, color))
                text_lines.append((column - len(note) // 2, label_y + 1, note, note_color))
                sprites.append((sprite, column, label_y + 2, 1.0))

        # Continue with OBJECTIVE & MECHANICS after map symbols
        y += 15  # Leaves a blank line under the sprites
        heading = "OBJECTIVE & MECHANICS:"
        text_lines.append((utils.center_x(heading), y, heading, Colors.CYAN))

        # Objectives
        y += 2
        for text, color in HelpContent.get_objectives():
            text_lines.append((utils.center_x(text), y, text, color))
            y += 1

        # Core mechanics - left-aligned block, centered as a group
        y += 1
        mechanics_text = [f"{stat}: {desc}" for stat, desc, _ in HelpContent.get_core_mechanics()]
        block_x = utils.center_block_x(mechanics_text)
        for i, (stat, desc, color) in enumerate(HelpContent.get_core_mechanics()):
            text = mechanics_text[i]
            text_lines.append((block_x, y, text, color))
            y += 1

        # CONTROLS section
        y += 2
        heading = "CONTROLS:"
        text_lines.append((utils.center_x(heading), y, heading, Colors.CYAN))

        controls = HelpContent.get_controls(self.input_mapper)

        # Movement - left-aligned block, centered as group
        y += 2
        movement_text = [f"{label}: {desc}" for label, desc in controls["movement"]]
        block_x = utils.center_block_x(movement_text)
        for label, desc in controls["movement"]:
            text = f"{label}: {desc}"
            text_lines.append((block_x, y, text, Colors.WHITE))
            y += 1

        # Screen shortcuts - left-aligned block, centered as group
        y += 1
        screens = controls["screens"]
        screen_text = [f"{label}: {desc}" for label, desc in screens]
        block_x = utils.center_block_x(screen_text)
        for label, desc in screens:
            text = f"{label}: {desc}"
            text_lines.append((block_x, y, text, Colors.WHITE))
            y += 1

        # Inventory controls - left-aligned block, centered as group
        y += 1
        inventory_text = [f"{label}: {desc}" for label, desc in controls["inventory"]]
        block_x = utils.center_block_x(inventory_text)
        for label, desc in controls["inventory"]:
            text = f"{label}: {desc}"
            text_lines.append((block_x, y, text, Colors.WHITE))
            y += 1

        # NOTE: Mouse and Debug controls removed to fit within screen bounds
        # Mouse controls are intuitive, debug is Shift+F12

        return {
            "title": "MAP, OBJECTIVE, & CONTROLS",
            "sprites": sprites,
            "sprites_centered": True,
            "text_lines": text_lines,
        }

    def _build_page_2(self) -> dict:
        """Page 2/3: ITEMS & ENEMIES with sprites (two-column centered layout)."""
        # Load enemy data from HelpContent
        enemies = HelpContent.get_enemy_data()
        enemy_order = [
            "Scanner",
            "Firewall",
            "Patrol",
            "Bot",
            "Hunter",
            "Virus",
            "Inhibitor",
            "Admin Avatar",
        ]

        # Calculate centered two-column layout
        # Left column width: ~25 chars, Gap: 8 chars, Right column width: ~30 chars
        # Total: 63 chars, centered on 80-char screen = start at (80-63)/2 = 8.5 ~= 9
        # Sprites end just left of the text (sprites_left_of_text), whatever the
        # window size, so both use the text's column.
        left_text_x = left_sprite_x = 9
        right_text_x = right_sprite_x = 42

        # Sprites - left column power-ups, right column enemies
        sprites = [
            # LEFT COLUMN - Power-ups
            ("codehack", left_sprite_x, 8, 1.0),
            ("exploit", left_sprite_x, 12, 1.0),
            ("cpu_node", left_sprite_x, 16, 1.0),
            ("cooling_node", left_sprite_x, 20, 1.0),
            ("ghost_node", left_sprite_x, 24, 1.0),
            ("cpu_upgrade", left_sprite_x, 31, 1.0),
            ("ram_upgrade", left_sprite_x, 35, 1.0),
            ("cooling_upgrade", left_sprite_x, 39, 1.0),
        ]

        # RIGHT COLUMN - Enemy sprites (more spacing between enemies)
        enemy_y_positions = [9, 13, 17, 21, 25, 29, 33, 37]
        for i, enemy_name in enumerate(enemy_order):
            if i < len(enemy_y_positions):
                sprites.append((enemy_name, right_sprite_x, enemy_y_positions[i], 1.0))

        text_lines = []

        # LEFT COLUMN - Power-ups
        text_lines.append((left_text_x, 6, "POWER-UPS:", Colors.CYAN))

        # Code Patch & Exploit
        text_lines.append((left_text_x, 8, "Code Patch", Colors.ELECTRIC_PURPLE))
        text_lines.append((left_text_x, 9, "Random boost or repair", Colors.LIGHT_GRAY))

        text_lines.append((left_text_x, 12, "Exploit", self.NEON_PINK))
        text_lines.append((left_text_x, 13, "Combat/utility tool", Colors.LIGHT_GRAY))

        # Nodes
        text_lines.append((left_text_x, 16, "CPU Node", Colors.RED))
        text_lines.append((left_text_x, 17, "+20 HP restore", Colors.LIGHT_GRAY))

        text_lines.append((left_text_x, 20, "Cooling Node", Colors.CYAN))
        text_lines.append((left_text_x, 21, "-20 heat", Colors.LIGHT_GRAY))

        text_lines.append((left_text_x, 24, "Ghost Node", Colors.ELECTRIC_PURPLE))
        text_lines.append((left_text_x, 25, "-20% trace (blind spot)", Colors.LIGHT_GRAY))

        # Upgrades
        text_lines.append((left_text_x, 29, "PERMANENT UPGRADES:", Colors.CYAN))

        text_lines.append((left_text_x, 31, "CPU Upgrade", Colors.ELECTRIC_BLUE))
        text_lines.append((left_text_x, 32, "+20 max CPU", Colors.YELLOW))

        text_lines.append((left_text_x, 35, "RAM Upgrade", Colors.ELECTRIC_BLUE))
        text_lines.append((left_text_x, 36, "+4 RAM", Colors.YELLOW))

        text_lines.append((left_text_x, 39, "Cooling Upgrade", Colors.ELECTRIC_BLUE))
        text_lines.append((left_text_x, 40, "+20 heat tolerance", Colors.YELLOW))

        # RIGHT COLUMN - Enemies
        text_lines.append((right_text_x, 6, "ENEMIES:", Colors.CYAN))
        text_lines.append((right_text_x, 7, "(HP / Vision / Damage)", Colors.LIGHT_GRAY))

        # Render enemies from HelpContent
        for i, enemy_name in enumerate(enemy_order):
            if enemy_name in enemies and i < len(enemy_y_positions):
                data = enemies[enemy_name]
                y = enemy_y_positions[i]
                behavior = data["behavior"]
                color = HelpContent.ENEMY_COLORS[behavior]

                text_lines.append((right_text_x, y, enemy_name, color))

                # Format description line - always white
                desc = (
                    f"{data['cpu']} / {data['vision']} / {data['damage']} - {data['description']}"
                )
                text_lines.append((right_text_x, y + 1, desc, Colors.WHITE))

        return {
            "title": "ITEMS & ENEMIES",
            "sprites": sprites,
            "sprites_left_of_text": True,
            "text_lines": text_lines,
        }

    def _build_map_page(self) -> dict:
        """READING THE MAP: what the cones, badges, halos, arrows and bars mean."""
        gray, white = Colors.LIGHT_GRAY, Colors.WHITE
        disabled = ColorManager.get_enemy_state_color("disabled")
        left = [
            ("ENEMY BADGES:", Colors.CYAN),
            ("none  Unaware of you", self.ENEMY_UNAWARE),
            ("?     Alert, investigating", self.ENEMY_ALERT),
            ("!     Hostile, hunting you", self.ENEMY_HOSTILE),
            ("||    Disabled for now", disabled),
            ("White bar: CPU left", white),
            ("Number: CPU lost, gained", white),
            None,
            ("VISION CONES:", Colors.CYAN),
            ("Tiles an enemy can see", white),
            ("Yellow: unaware enemy", self.ENEMY_UNAWARE),
            ("Orange: alert enemy", self.ENEMY_ALERT),
            ("Red: hostile enemy", self.ENEMY_HOSTILE),
            ("Thicker outline = worse", gray),
            ("Admin: sees you anywhere", self.ENEMY_HOSTILE),
            None,
            ("ARROWS:", Colors.CYAN),
            ("An enemy's next 3 moves", white),
            ("Biggest arrow is next", gray),
        ]
        right = [
            ("YOU:", Colors.CYAN),
            ("White ring: always you", white),
            ("Cyan glow: normal", Colors.CYAN),
            ("Red: CPU, heat or trace", Colors.RED),
            ("  is critical", Colors.RED),
            ("Blue: invisible", Colors.INVISIBLE),
            ("Green: infected", Colors.VIRUS),
            ("Yellow: slowed", Colors.SLOW),
            None,
            ("PICKUPS:", Colors.CYAN),
            ("Pale halo: safe to take", white),
            ("Code patch dots by color:", white),
            ("CODE_DOTS", white),
            None,
            ("THE MAP:", Colors.CYAN),
            ("Red frame: trace over 75%", Colors.RED),
            ("Red flash: you were hit", Colors.RED),
            ("Dim rooms: remembered", gray),
            ("Faint static: unexplored", gray),
        ]
        text_lines = []
        for x, lines in ((7, left), (44, right)):
            for row, line in enumerate(lines):
                if line and line[0] == "CODE_DOTS":
                    # 1 to 6 dots, each count in the colour of the code it marks
                    for i, name in enumerate(CODE_HACK_COLORS):
                        color = Colors.get_color(name.upper())
                        text_lines.append((x + 3 + 3 * i, 6 + 2 * row, str(i + 1), color))
                elif line:
                    heading = line[1] == Colors.CYAN and line[0].endswith(":")
                    text_lines.append((x if heading else x + 1, 6 + 2 * row, *line))
        # Drawn examples beside the text, with the map's own textures: a hostile
        # enemy with its badge, you in your ring, a code patch with its dots
        examples = [("hostile_enemy", 37, 7), ("player", 73, 7), ("code_patch", 73, 25)]
        return {
            "title": "READING THE MAP",
            "sprites": [],
            "examples": examples,
            "text_lines": text_lines,
        }

    def _build_page_3(self) -> dict:
        """Page 3/4: EXPLOITS & STATUS EFFECTS (2-column layout, no sprites)."""
        text_lines = []

        # Two-column positions (narrower left column with 2-line exploits, wider gap)
        left_x = 5
        right_x = 42  # More gap between columns

        exploits = HelpContent.get_exploits()
        effects = HelpContent.get_status_effects()

        # LEFT COLUMN - COMBAT EXPLOITS (2 lines per exploit)
        y_left = 4
        text_lines.append((left_x, y_left, "COMBAT EXPLOITS:", Colors.CYAN))
        y_left += 2

        for name, desc, color in exploits["combat"]:
            text_lines.append((left_x + 1, y_left, name, color))  # Name in color
            y_left += 1
            text_lines.append((left_x + 1, y_left, desc, Colors.WHITE))  # Description in white
            y_left += 1

        y_left += 2  # Spacing between sections

        # LEFT COLUMN - STEALTH EXPLOITS (2 lines per exploit)
        text_lines.append((left_x, y_left, "STEALTH EXPLOITS:", Colors.CYAN))
        y_left += 2

        for name, desc, color in exploits["stealth"]:
            text_lines.append((left_x + 1, y_left, name, color))  # Name in color
            y_left += 1
            text_lines.append((left_x + 1, y_left, desc, Colors.WHITE))  # Description in white
            y_left += 1

        y_left += 2  # Spacing between sections

        # LEFT COLUMN - UTILITY EXPLOITS (2 lines per exploit)
        text_lines.append((left_x, y_left, "UTILITY EXPLOITS:", Colors.CYAN))
        y_left += 2

        for name, desc, color in exploits["utility"]:
            text_lines.append((left_x + 1, y_left, name, color))  # Name in color
            y_left += 1
            text_lines.append((left_x + 1, y_left, desc, Colors.WHITE))  # Description in white
            y_left += 1

        # RIGHT COLUMN - STATUS EFFECTS (2 lines per effect)
        y_right = 4
        text_lines.append((right_x, y_right, "STATUS EFFECTS:", Colors.CYAN))
        y_right += 2

        for name, desc, color in effects["positive"]:
            text_lines.append((right_x + 1, y_right, name, color))  # Name in color
            y_right += 1
            text_lines.append((right_x + 1, y_right, desc, Colors.WHITE))  # Description in white
            y_right += 1

        y_right += 1  # Blank line between positive and negative effects

        for name, desc, color in effects["negative"]:
            text_lines.append((right_x + 1, y_right, name, color))  # Name in color
            y_right += 1
            text_lines.append((right_x + 1, y_right, desc, Colors.WHITE))  # Description in white
            y_right += 1

        y_right += 2  # Spacing between sections

        # RIGHT COLUMN - SURVIVAL TIPS (with wrapping for long lines)
        text_lines.append((right_x, y_right, "SURVIVAL TIPS:", Colors.YELLOW))
        y_right += 2

        tips = HelpContent.get_survival_tips()
        max_width = 28  # Right column width (reduced for more right padding)
        for text, color in tips:
            # Word wrap using textwrap
            wrapped_lines = textwrap.wrap(text, width=max_width)
            for line in wrapped_lines:
                text_lines.append((right_x + 1, y_right, line, color))
                y_right += 1
            # Extra blank line after each complete tip
            y_right += 2

        return {
            "title": "EXPLOITS & STATUS EFFECTS",
            "sprites": [],  # Text-only page
            "text_lines": text_lines,
        }

    def _build_page_4(self) -> dict:
        """Page 4/4: GAMEPAD CONTROLS (text-only, no sprites)."""
        text_lines = []
        utils = ScreenRenderingUtils

        # Pass input_mapper for dynamic button hints
        gamepad_controls = HelpContent.get_gamepad_controls(self.input_mapper)

        # Start with title
        y = 4
        # Note about customization
        note = "(Customizable in Controls)"
        text_lines.append((utils.center_x(note), y, note, Colors.LIGHT_GRAY))
        y += 3

        # GAMEPLAY section
        text_lines.append((5, y, "GAMEPLAY:", Colors.CYAN))
        y += 2

        for label, desc in gamepad_controls["gameplay"]:
            text = f"{label:<20} {desc}"
            text_lines.append((7, y, text, Colors.WHITE))
            y += 1

        y += 2

        # LOOK MODE section
        text_lines.append((5, y, "LOOK MODE:", Colors.CYAN))
        y += 2

        for label, desc in gamepad_controls["look_mode"]:
            text = f"{label:<20} {desc}"
            text_lines.append((7, y, text, Colors.WHITE))
            y += 1

        y += 2

        # TARGETING section
        text_lines.append((5, y, "TARGETING:", Colors.CYAN))
        y += 2

        for label, desc in gamepad_controls["targeting"]:
            text = f"{label:<20} {desc}"
            text_lines.append((7, y, text, Colors.WHITE))
            y += 1

        y += 2

        # MENUS section
        text_lines.append((5, y, "MENUS & INVENTORY:", Colors.CYAN))
        y += 2

        for label, desc in gamepad_controls["menus"]:
            text = f"{label:<20} {desc}"
            text_lines.append((7, y, text, Colors.WHITE))
            y += 1

        return {
            "title": "GAMEPAD CONTROLS",
            "sprites": [],  # Text-only page
            "text_lines": text_lines,
        }

    # Rendering methods (unchanged from original)
    def render(self, console: tcod.console.Console) -> None:
        """Render the current help page."""
        self._build_pages()

        if not self.pages or self.current_page >= len(self.pages):
            logging.error(
                f"Invalid page state: current={self.current_page}, total={len(self.pages)}"
            )
            return

        page = self.pages[self.current_page]
        self._render_text_layer(console, page)

    def render_sprites(self):
        """Render sprites directly to SDL renderer."""
        if not self.pages_built:
            self._build_pages()

        if not self.pages or self.current_page >= len(self.pages):
            return

        page = self.pages[self.current_page]

        if page.get("examples"):
            self._render_examples(page["examples"])
        if not page.get("sprites"):
            return

        renderer = self.context.sdl_renderer
        # Get actual window dimensions in pixels (not console dimensions!)
        window_width, window_height = self.context.sdl_window.size

        for sprite_data in page["sprites"]:
            sprite_name, char_x, char_y, scale = sprite_data

            texture = self.tile_manager.get_tile(sprite_name)
            if texture is None:
                raise RuntimeError(
                    f"Failed to load sprite '{sprite_name}' for help menu.\n"
                    f"This sprite should be available in the TileManager.\n"
                    f"Check that all sprites are properly loaded during initialization."
                )

            # Use CoordinateHelpers to convert console coords to pixels
            pixel_x, pixel_y = CoordinateHelpers.char_to_pixel_coords(
                console_x=char_x,
                console_y=char_y,
                window_width=window_width,
                window_height=window_height,
                console_width=GameConfig.SCREEN_WIDTH,
                console_height=GameConfig.SCREEN_HEIGHT,
            )

            scaled_width = int(self.tile_manager.tile_width * scale)
            scaled_height = int(self.tile_manager.tile_height * scale)

            if page.get("sprites_left_of_text"):
                pixel_x = max(0, pixel_x - scaled_width - SPRITE_TEXT_GAP)
            elif page.get("sprites_centered"):
                pixel_x = max(0, pixel_x - scaled_width // 2)

            dest_rect = (pixel_x, pixel_y, scaled_width, scaled_height)
            renderer.copy(texture, dest=dest_rect)

    def _render_examples(self, examples: list) -> None:
        """Map cues drawn as on the map: (kind, column, row) for a tile whose top
        left is at that console cell."""
        from rsp.rendering.player_ring import ring_rect, ring_size
        from rsp.rendering.state_markers import marker_rect, pip_rect

        renderer = self.context.sdl_renderer
        window_width, window_height = self.context.sdl_window.size
        tm = self.tile_manager
        overlays = tm.tile_mappings["overlays"]
        for kind, char_x, char_y in examples:
            x, y = CoordinateHelpers.char_to_pixel_coords(
                console_x=char_x,
                console_y=char_y,
                window_width=window_width,
                window_height=window_height,
                console_width=GameConfig.SCREEN_WIDTH,
                console_height=GameConfig.SCREEN_HEIGHT,
            )
            tile_rect = (x, y, tm.tile_width, tm.tile_height)
            if kind == "player":
                ring_cfg = overlays["player_ring"]
                size = ring_size(tm.tile_width, ring_cfg)
                renderer.copy(tm.get_player_ring(), dest=ring_rect(tile_rect, size, ring_cfg))
                renderer.copy(tm.get_tile("player"), dest=tile_rect)
            elif kind == "hostile_enemy":
                renderer.copy(tm.get_tile("Hunter"), dest=tile_rect)
                scale = overlays["state_markers"]["scale"]
                renderer.copy(tm.get_state_marker("hostile"), dest=marker_rect(tile_rect, scale))
            elif kind == "code_patch":
                texture = tm.get_tile("codehack")
                tinted = tm.is_tintable("codehack")
                if tinted:
                    texture.color_mod = Colors.GOLDEN
                renderer.copy(texture, dest=tile_rect)
                if tinted:
                    texture.color_mod = (255, 255, 255)
                scale = overlays["code_pips"]["scale"]
                renderer.copy(tm.get_code_pips("golden"), dest=pip_rect(tile_rect, scale))

    def _render_text_layer(self, console: tcod.console.Console, page: dict):
        """Render text layer with transparency for sprites."""
        console.clear()

        CoordinateHelpers.set_alpha_region(
            console, x=0, y=0, width=console.width, height=console.height, alpha=0
        )

        # Render title
        title = page.get("title", "HELP")
        title_x = GameConfig.SCREEN_WIDTH // 2 - len(title) // 2
        render_char_safe(console, title_x, 2, title, fg=Colors.YELLOW, bg=Colors.BLACK)

        # Render page indicator
        page_indicator = f"Page {self.current_page + 1}/{len(self.pages)}"
        indicator_x = GameConfig.SCREEN_WIDTH - len(page_indicator) - 2
        render_char_safe(
            console, indicator_x, 2, page_indicator, fg=Colors.LIGHT_GRAY, bg=Colors.BLACK
        )

        # Render text lines
        for x, y, text, color in page.get("text_lines", []):
            render_char_safe(console, x, y, text, fg=color, bg=Colors.BLACK)

        # Render navigation help - dynamically reflects current bindings
        nav_text = get_help_screen_help(self.input_mapper)
        nav_x = GameConfig.SCREEN_WIDTH // 2 - len(nav_text) // 2
        render_char_safe(
            console, nav_x, GameConfig.SCREEN_HEIGHT - 2, nav_text, fg=Colors.CYAN, bg=Colors.BLACK
        )

    # Input handling methods
    def get_context(self) -> InputContext:
        """Get current input context for this menu."""
        return InputContext.HELP

    def get_default_return(self) -> str:
        """Graphical help menu returns empty string by default."""
        return ""

    def execute_action(self, action: InputAction) -> str:
        """Execute an InputAction and return menu command."""
        # Navigation - HORIZONTAL ONLY (left/right for page navigation)
        # Vertical navigation disabled to prevent accidental diagonal movements
        if action in (InputAction.NAVIGATE_LEFT, InputAction.MOVE_WEST):
            self._previous_page()
            return ""
        elif action in (InputAction.NAVIGATE_RIGHT, InputAction.MOVE_EAST):
            self._next_page()
            return ""

        # Cancel/Back
        elif action == InputAction.CANCEL:
            return "back"

        # Explicitly ignore vertical navigation (prevents diagonal stick issues)
        elif action in (
            InputAction.NAVIGATE_UP,
            InputAction.NAVIGATE_DOWN,
            InputAction.MOVE_NORTH,
            InputAction.MOVE_SOUTH,
        ):
            return ""  # Do nothing

        return ""

    def handle_mouse_motion(self, event) -> str:
        """Handle mouse motion (not used in graphical help menu)."""
        return ""

    def handle_right_click(self, event) -> str:
        """Handle right-click - return to previous menu."""
        return "back"

    def handle_mouse_wheel(self, event) -> str:
        """Handle mouse wheel - navigate pages."""
        if hasattr(event, "y"):
            if event.y > 0:
                self._previous_page()
            elif event.y < 0:
                self._next_page()
            return ""
        return ""

    def _next_page(self):
        """Navigate to next page."""
        if self.current_page < len(self.pages) - 1:
            self.current_page += 1

    def _previous_page(self):
        """Navigate to previous page."""
        if self.current_page > 0:
            self.current_page -= 1

    def navigate_right(self):
        """Navigate right (next page)."""
        self._next_page()

    def navigate_left(self):
        """Navigate left (previous page)."""
        self._previous_page()
