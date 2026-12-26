#!/usr/bin/env python3
"""
Status bar rendering for top and bottom UI panels.

Handles rendering of:
- Top status bar: CPU, heat, trace, RAM with color-coded values
- Bottom panel: Equipped exploits and temporary conditions

Extracted from game_rendering_ui.py to improve modularity.
"""


import tcod

from rsp.core.config import GameConfig
from rsp.core.data import GameData
from rsp.entities.base import Colors
from rsp.ui.common import render_char_safe
from rsp.utils.color_thresholds import ColorThresholdManager
from rsp.utils.unicode import GameGlyphs

# The empty part of a meter, a little lighter than the panel
METER_TRACK = (24, 30, 44)


def meter_cells(share: float, width: int) -> int:
    """How many of a meter's cells are lit: none when empty, at least one when not."""
    if share <= 0:
        return 0
    return min(width, max(1, round(share * width)))


def meter_color(color: tuple[int, int, int]) -> tuple[int, int, int]:
    """The lit part of a meter: the text's colour, dark enough to read the text on."""
    return tuple(round(c * 0.2 + b * 0.8) for c, b in zip(color, Colors.UI_BG, strict=True))


SHORT_CONDITION_NAMES = {
    "traffic_masquerade_turns": "Invisible",
    "movement_slowed_turns": "Slowed",
}


def status_gap(lengths: list[int], start: int, width: int) -> int:
    """Columns between status parts: 2 when they all fit that way, else 1."""
    needed = start + sum(lengths) + 2 * (len(lengths) - 1)
    return 2 if needed <= width else 1


def fit_conditions(texts: list[str], width: int) -> tuple[int, str]:
    """How many conditions (single-space separated) fit in width columns, and
    the marker for the rest ("" when all fit)."""

    def used(n: int) -> int:
        return sum(len(t) for t in texts[:n]) + max(0, n - 1)

    if used(len(texts)) <= width:
        return len(texts), ""
    for n in range(len(texts) - 1, -1, -1):
        marker = f"+{len(texts) - n} more"
        if used(n) + (1 if n else 0) + len(marker) <= width:
            return n, marker
    return 0, ""


class StatusBarRenderer:
    """
    Renders top and bottom status bars for player information.

    Top bar displays: CPU, heat, trace level, RAM
    Bottom panel displays: Equipped exploits and temporary conditions
    """

    def __init__(self, settings=None):
        """
        Initialize status bar renderer.

        Args:
            settings: GameSettings instance (optional, for UI color)
        """
        self.settings = settings
        # Instance variable to store exploit positions for mouse click detection
        self.last_exploit_positions = []

    def render_top_status_bar(self, console: tcod.console.Console, game):
        """
        Render the top status bar with player resources.

        Displays CPU, heat, trace, and RAM with color-coded values, each over a
        bar that fills with its share of the maximum.
        Stays within game area width (help text is in log panel).

        Args:
            console: TCOD console to render to
            game: GameEngine with player stats
        """
        # Get UI color from settings
        ui_color = self.settings.get_ui_color_rgb() if self.settings else Colors.CYAN

        # Clear the entire top status area (rows 0-1)
        for y in range(2):
            for x in range(GameConfig.SCREEN_WIDTH):
                render_char_safe(console, x, y, " ", fg=Colors.UI_TEXT, bg=Colors.UI_BG)

        # Color coding for status values (using centralized thresholds)
        cpu_color = ColorThresholdManager.get_cpu_color(game.player.cpu, game.player.max_cpu)
        heat_color = ColorThresholdManager.get_heat_color(game.player.heat, game.player.max_heat)
        trace_color = ColorThresholdManager.get_trace_color(game.player.trace_level)
        ram_color = Colors.RED if game.player.ram_used > game.player.ram_total else Colors.GREEN

        # Build status line (only left side stats - help text goes in log panel)
        status_parts = [
            f"CPU:{game.player.cpu:3d}/{game.player.max_cpu}",
            (
                f"Heat:{game.player.heat:3d}/{game.player.max_heat}°C"
                if game.player.max_heat > 100
                else f"Heat:{game.player.heat:3d}°C"
            ),
            f"Trace:{int(game.player.trace_level):3d}%",
            f"RAM:{game.player.ram_used}/{game.player.ram_total}GB",
        ]

        colors = [cpu_color, heat_color, trace_color, ram_color]
        player = game.player
        shares = [
            player.cpu / max(1, player.max_cpu),
            player.heat / max(1, player.max_heat),
            player.trace_level / GameConfig.MAX_TRACE_LEVEL,
            player.ram_used / max(1, player.ram_total),
        ]

        # Add ascension indicator if above A0
        if hasattr(game, "ascension_level") and game.ascension_level > 0:
            status_parts.append(f"A{game.ascension_level}")
            colors.append(Colors.CYAN)
            shares.append(None)  # Not a meter

        # Prologue mode: Show visibility status (CONCEALED/EXPOSED/TOO CLOSE!)
        if getattr(game, "prologue_mode", False):
            vis_text, vis_color = self._get_visibility_status(game)
            status_parts.append(vis_text)
            colors.append(vis_color)
            shares.append(None)

        # Render status text on row 0, every part in the game area: the gap
        # between parts narrows when the numbers get long
        x_pos = 1
        gap = status_gap([len(part) for part in status_parts], x_pos, GameConfig.GAME_AREA_WIDTH())
        for part, color, share in zip(status_parts, colors, shares, strict=True):
            # Keep status bar in game area only
            if x_pos + len(part) <= GameConfig.GAME_AREA_WIDTH():
                track = Colors.UI_BG if share is None else METER_TRACK
                render_char_safe(console, x_pos, 0, part, fg=color, bg=track)
                lit = part[: meter_cells(share or 0, len(part))]
                if lit:
                    render_char_safe(console, x_pos, 0, lit, fg=color, bg=meter_color(color))
                x_pos += len(part) + gap

        if getattr(game, "prologue_mode", False):
            # Play TOO CLOSE audio cue when spotted in blind spot
            if getattr(game, "prologue_spotted_in_blind_spot", False):
                try:
                    game.sound_manager.play_sound("alert", volume_modifier=0.5)
                except (RuntimeError, OSError, AttributeError):
                    pass  # Audio failure is non-critical
                game.prologue_spotted_in_blind_spot = False

        # Bottom border of status bar (row 1) - horizontal line with UI color
        # Use T-piece where it meets the vertical log border
        for x in range(GameConfig.SCREEN_WIDTH):
            if x == GameConfig.GAME_AREA_WIDTH():
                # T-piece where horizontal status bar meets vertical log border (╦ points down)
                render_char_safe(
                    console, x, 1, GameGlyphs.WALL_T_DOWN, fg=ui_color, bg=Colors.UI_BG
                )
            else:
                render_char_safe(
                    console, x, 1, GameGlyphs.WALL_HORIZONTAL, fg=ui_color, bg=Colors.UI_BG
                )

    def render_bottom_panel(self, console: tcod.console.Console, game):
        """
        Render the bottom panel with exploits and conditions.

        Displays:
        - Equipped exploits (up to 5, with heat feasibility colors)
        - Active temporary conditions with turn counts

        Args:
            console: TCOD console to render to
            game: GameEngine with player inventory and effects
        """
        # Get UI color from settings
        ui_color = self.settings.get_ui_color_rgb() if self.settings else Colors.CYAN

        # Clear panel area (full screen width to accommodate all exploits)
        for x in range(GameConfig.SCREEN_WIDTH):
            for y in range(GameConfig.PANEL_Y(), GameConfig.SCREEN_HEIGHT):
                render_char_safe(console, x, y, " ", fg=Colors.UI_TEXT, bg=Colors.UI_BG)

        # Panel border - horizontal line with UI color
        # Use T-piece where it meets the vertical log border
        for x in range(GameConfig.SCREEN_WIDTH):
            if x == GameConfig.GAME_AREA_WIDTH():
                # T-piece where horizontal bottom panel meets vertical log border (╩ points up)
                render_char_safe(
                    console,
                    x,
                    GameConfig.PANEL_Y(),
                    GameGlyphs.WALL_T_UP,
                    fg=ui_color,
                    bg=Colors.UI_BG,
                )
            else:
                render_char_safe(
                    console,
                    x,
                    GameConfig.PANEL_Y(),
                    GameGlyphs.WALL_HORIZONTAL,
                    fg=ui_color,
                    bg=Colors.UI_BG,
                )

        # Equipped exploits (2 lines)
        self._render_equipped_exploits_panel(console, game)

        # Temporary conditions/effects (1 line)
        self._render_temporary_conditions(console, game)

        # While aiming or looking around: the mode and the keys that work in it
        hint = self._get_mode_hint(game)
        if hint:
            render_char_safe(
                console, 1, GameConfig.SCREEN_HEIGHT - 1, hint, fg=Colors.WHITE, bg=Colors.UI_ACCENT
            )

        # Render "Inv" button in bottom right corner for mouse users with hover highlighting
        inv_button_text = "[Inv]"
        inv_button_x = GameConfig.SCREEN_WIDTH - len(inv_button_text) - 1
        inv_button_y = GameConfig.SCREEN_HEIGHT - 1  # Bottom row

        # Check if mouse is hovering over Inv button
        mouse_tile_x = game.last_mouse_tile_x
        mouse_tile_y = game.last_mouse_tile_y
        is_inv_hovered = (
            mouse_tile_x is not None
            and mouse_tile_y is not None
            and mouse_tile_y == inv_button_y
            and inv_button_x <= mouse_tile_x < inv_button_x + len(inv_button_text)
        )

        # Use highlight background if hovered
        inv_bg = Colors.UI_HIGHLIGHT if is_inv_hovered else Colors.UI_BG
        render_char_safe(
            console, inv_button_x, inv_button_y, inv_button_text, fg=Colors.YELLOW, bg=inv_bg
        )

    @staticmethod
    def _get_mode_hint(game) -> str:
        """Hint line for targeting or look mode, empty in normal play."""
        from rsp.ui.help_hints import get_look_mode_hint, get_targeting_hint

        if game.targeting_mode and game.targeting_exploit in GameData.EXPLOITS:
            name = GameData.EXPLOITS[game.targeting_exploit].name
            return get_targeting_hint(name, game.get_input_mapper())
        if game.look_mode:
            return get_look_mode_hint(game.get_input_mapper())
        return ""

    def _render_equipped_exploits_panel(self, console: tcod.console.Console, game):
        """
        Render equipped exploits across two lines.

        Shows exploits 1-3 on first line, 4-5 on second line.
        Colors exploits green if usable (heat cost fits), red if too hot.
        Accounts for exploit efficiency temporary effect reducing heat cost.
        Stores positions for mouse click detection.

        Args:
            console: TCOD console to render to
            game: GameEngine with player inventory and heat
        """
        y1 = GameConfig.PANEL_Y() + 1
        y2 = GameConfig.PANEL_Y() + 2

        render_char_safe(console, 1, y1, "Exploits:", fg=Colors.ELECTRIC_PURPLE, bg=Colors.UI_BG)

        equipped_exploits = game.player.inventory_manager.equipped_exploits[:5]

        # Clear stored positions for this render
        self.last_exploit_positions = []

        # Check if mouse is hovering over exploit bar area
        mouse_tile_x = game.last_mouse_tile_x
        mouse_tile_y = game.last_mouse_tile_y

        # Fixed layout: exploits 1,2,3 on first line, 4,5 on second line
        line1_exploits = []
        line2_exploits = []

        for i, exploit_key in enumerate(equipped_exploits):
            if exploit_key in GameData.EXPLOITS:
                from rsp.combat.combat import exploit_heat_cost

                exploit = GameData.EXPLOITS[exploit_key]
                heat_cost = exploit_heat_cost(exploit, game)

                heat_ok = game.player.heat + heat_cost <= game.player.max_heat
                color = Colors.GREEN if heat_ok else Colors.RED
                exploit_text = f"{i+1}.{exploit.name}"

                # First 3 exploits go on first line, remaining on second line
                if i < 3:
                    line1_exploits.append((exploit_key, exploit_text, color, i))
                else:
                    line2_exploits.append((exploit_key, exploit_text, color, i))

        # Render first line exploits
        x_pos = 11
        for exploit_key, exploit_text, color, slot in line1_exploits:
            # Check if mouse is hovering over this exploit
            text_width = len(exploit_text)
            is_hovered = (
                mouse_tile_x is not None
                and mouse_tile_y is not None
                and mouse_tile_y == y1
                and x_pos <= mouse_tile_x < x_pos + text_width
            )

            # Store position for click detection
            self.last_exploit_positions.append(
                {"slot": slot, "x": x_pos, "y": y1, "width": text_width, "exploit_key": exploit_key}
            )

            # Determine background color (Phase 3.4: Gamepad visual feedback)
            # Priority: selected (gamepad) > hovered (mouse)
            is_selected = (
                slot == game.selected_exploit_index
                if hasattr(game, "selected_exploit_index")
                else False
            )
            if is_selected:
                # Subtle highlight for gamepad-selected exploit (shows which RT will fire)
                bg = Colors.UI_ACCENT
                render_char_safe(console, x_pos - 1, y1, "►", fg=Colors.WHITE, bg=Colors.UI_BG)
            elif is_hovered:
                # Subtle highlight for mouse hover
                bg = Colors.UI_HIGHLIGHT
            else:
                bg = Colors.UI_BG

            render_char_safe(console, x_pos, y1, exploit_text, fg=color, bg=bg)
            x_pos += text_width + 2

        # Render second line exploits
        if line2_exploits:
            render_char_safe(
                console, 1, y2, "        ", fg=Colors.ELECTRIC_PURPLE, bg=Colors.UI_BG
            )  # Indent to align
            x_pos = 11
            for exploit_key, exploit_text, color, slot in line2_exploits:
                # Check if mouse is hovering over this exploit
                text_width = len(exploit_text)
                is_hovered = (
                    mouse_tile_x is not None
                    and mouse_tile_y is not None
                    and mouse_tile_y == y2
                    and x_pos <= mouse_tile_x < x_pos + text_width
                )

                # Store position for click detection
                self.last_exploit_positions.append(
                    {
                        "slot": slot,
                        "x": x_pos,
                        "y": y2,
                        "width": text_width,
                        "exploit_key": exploit_key,
                    }
                )

                # Determine background color (Phase 3.4: Gamepad visual feedback)
                # Priority: selected (gamepad) > hovered (mouse)
                is_selected = (
                    slot == game.selected_exploit_index
                    if hasattr(game, "selected_exploit_index")
                    else False
                )
                if is_selected:
                    # Subtle highlight for gamepad-selected exploit (shows which RT will fire)
                    bg = Colors.UI_ACCENT
                    render_char_safe(console, x_pos - 1, y2, "►", fg=Colors.WHITE, bg=Colors.UI_BG)
                elif is_hovered:
                    # Subtle highlight for mouse hover
                    bg = Colors.UI_HIGHLIGHT
                else:
                    bg = Colors.UI_BG

                render_char_safe(console, x_pos, y2, exploit_text, fg=color, bg=bg)
                x_pos += text_width + 2

    def _render_temporary_conditions(self, console: tcod.console.Console, game):
        """
        Render all active temporary conditions with turn counts.

        Displays player effects (speed boost, data mimic, etc.), threat scan,
        and speed moves remaining. Uses color-coded display matching the
        effect type (e.g., data code colors for code effects).

        Args:
            console: TCOD console to render to
            game: GameEngine with player temporary_effects and game_state
        """
        y = GameConfig.PANEL_Y() + 3

        conditions = []

        # Player temporary effects (from codes and other sources); harmful ones
        # first, so they are the last to go when the row is full
        effects = sorted(
            game.player.temporary_effects.items(),
            key=lambda item: item[0] not in ("virus_turns", "movement_slowed_turns"),
        )
        for effect_name, turns in effects:
            if turns > 0:
                # Invisible and Slowed, as the map help's halo legend calls them
                display_name = SHORT_CONDITION_NAMES.get(effect_name) or (
                    effect_name.replace("_turns", "").replace("_", " ").title()
                )
                condition_text = f"{display_name}({turns})"

                # Color conditions based on their type
                if effect_name == "traffic_masquerade_turns":
                    color = Colors.BLUE  # Invisible effect
                elif effect_name == "speed_boost_turns":
                    color = self._get_data_code_color_for_effect(game, "speed_boost", Colors.YELLOW)
                elif effect_name == "movement_slowed_turns":
                    color = Colors.SLOW  # Same yellow as the player's halo and the map help
                elif effect_name == "enhanced_vision_turns":
                    color = self._get_data_code_color_for_effect(
                        game, "enhanced_vision", Colors.ELECTRIC_BLUE
                    )
                elif effect_name == "exploit_efficiency_turns":
                    color = self._get_data_code_color_for_effect(
                        game, "exploit_efficiency", Colors.ELECTRIC_PURPLE
                    )
                elif effect_name == "virus_turns":
                    color = Colors.VIRUS  # Same green as the player's halo
                else:
                    color = Colors.WHITE  # Default color for other effects

                conditions.append((condition_text, color))

        # Threat scan effect
        if game.game_state.threat_scan_turns > 0:
            conditions.append(
                (f"Threat Scan({game.game_state.threat_scan_turns})", Colors.ELECTRIC_PURPLE)
            )

        # Speed moves remaining (from speed boost)
        if game.player.speed_moves_remaining > 0:
            conditions.append((f"Speed Moves({game.player.speed_moves_remaining})", Colors.YELLOW))

        if conditions:
            # Print the "Conditions:" label
            x = 1
            render_char_safe(console, x, y, "Conditions: ", fg=Colors.CYAN, bg=Colors.UI_BG)
            x += len("Conditions: ")

            # As many as fit on the row, then how many more there are
            shown, marker = fit_conditions(
                [text for text, _ in conditions], GameConfig.SCREEN_WIDTH - 1 - x
            )
            for i, (condition_text, color) in enumerate(conditions[:shown]):
                if i > 0:
                    render_char_safe(console, x, y, " ", fg=Colors.CYAN, bg=Colors.UI_BG)
                    x += 1
                render_char_safe(console, x, y, condition_text, fg=color, bg=Colors.UI_BG)
                x += len(condition_text)
            if marker:
                x += 1 if shown else 0
                render_char_safe(console, x, y, marker, fg=Colors.UI_TEXT, bg=Colors.UI_BG)
        else:
            render_char_safe(console, 1, y, "Conditions: None", fg=Colors.UI_TEXT, bg=Colors.UI_BG)

    def _get_data_code_color_for_effect(
        self, game, effect_key: str, fallback_color: tuple[int, int, int]
    ) -> tuple[int, int, int]:
        """
        Get the data code color for a specific effect from current game.

        Looks up which color code provides the given effect in this game
        instance (since code effects are randomized per game). Returns
        the matching color or fallback if not found.

        Args:
            game: GameEngine with code_hack_effects mapping
            effect_key: Effect name (e.g., 'speed_boost', 'enhanced_vision')
            fallback_color: Color to use if effect not found in mapping

        Returns:
            RGB color tuple matching the code that provides this effect
        """
        color_map = {
            "crimson": Colors.CRIMSON,
            "azure": Colors.AZURE,
            "emerald": Colors.EMERALD,
            "golden": Colors.GOLDEN,
            "violet": Colors.VIOLET,
            "silver": Colors.SILVER,
        }

        # Find which color has this effect in the current game
        for color_name, (effect, _) in game.code_hack_effects.items():
            if effect == effect_key:
                return color_map.get(color_name, fallback_color)

        return fallback_color

    def _get_visibility_status(self, game) -> tuple[str, tuple[int, int, int]]:
        """
        Get visibility status text and color for prologue mode.

        Three states:
        - CONCEALED (purple): In blind spot, hidden from enemies at range
        - EXPOSED (dim white): Not in blind spot, visible to enemies with LOS
        - TOO CLOSE! (red): In blind spot but spotted anyway (adjacent enemy)

        Args:
            game: GameEngine with player position and game_map

        Returns:
            Tuple of (status_text, color)
        """
        player_pos = game.player.position
        in_blind_spot = (player_pos.x, player_pos.y) in game.game_map.blind_spots

        # Check for TOO CLOSE! flash (spotted while in blind spot at adjacency)
        spotted_in_blind_spot = getattr(game, "prologue_spotted_in_blind_spot", False)
        if spotted_in_blind_spot and in_blind_spot:
            return "TOO CLOSE!", Colors.ALERT

        if in_blind_spot:
            return "CONCEALED", Colors.ELECTRIC_PURPLE
        else:
            return "EXPOSED", Colors.DIMMED
