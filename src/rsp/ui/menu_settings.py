#!/usr/bin/env python3
"""
Settings Menu for Rogue Signal Protocol.

Provides settings configuration for:
- Audio (Master/SFX/Music volumes)
- Graphics Mode (Glyph vs Graphics sprites)
- Particle Effects, Reduced Motion and High-Vis Cones
- UI Color themes
- Dialogue preferences
"""

import logging

import tcod

from rsp.core.config import GameConfig, GameSettings
from rsp.entities.base import Colors
from rsp.ui.common import render_char_safe
from rsp.ui.help_hints import get_settings_menu_help
from rsp.ui.menu_base import BaseMenu
from rsp.utils.colors import ColorManager


class SettingsMenu(BaseMenu):
    """Settings menu for audio, graphics, and help options."""

    # Rows from the box's bottom border up to the "* Restart Required" note: under
    # the last option of the longest (graphics mode) list
    RESTART_NOTE_ROWS_UP = 3

    def __init__(self, settings: GameSettings, menu_background=None, sound_manager=None):
        super().__init__(menu_background)
        self.settings = settings  # Store settings for modification
        self.menu_background = menu_background  # Reference to background manager
        self.sound_manager = sound_manager  # For live volume updates and sound previews

        self._build_options()

    def _build_options(self):
        """Build options list based on current graphics mode, in groups under
        section headers (not selectable).

        Some options (Particle Effects, Map Tile Size) only apply to graphics mode
        and are hidden in glyph/classic mode.
        """
        is_graphics_mode = self.settings.graphics_mode == "graphics"

        display = [
            {
                "name": "Graphics Mode",
                "type": "toggle",
                "key": "graphics_mode",
                "values": ["Classic", "Graphics"],
            },
        ]
        # Graphics-only options
        if is_graphics_mode:
            display += [
                {"name": "Particle Effects", "type": "bool_toggle", "key": "show_particle_effects"},
                {"name": "Reduced Motion", "type": "bool_toggle", "key": "reduced_motion"},
                {"name": "High-Vis Cones", "type": "bool_toggle", "key": "high_contrast_cones"},
                # Saved as ui_scale; named for what it changes: the text stays 80x50
                {"name": "Map Tile Size", "type": "ui_scale", "key": "ui_scale"},  # Restart
            ]
        display.append(
            {
                "name": "UI Color",
                "type": "ui_color",
                "key": "ui_color",
                "values": [
                    "Cyan",
                    "Purple",
                    "Magenta",
                    "Golden",
                    "Crimson",
                    "Azure",
                    "Emerald",
                    "Ivory",
                ],
            }
        )

        self.options = [
            {"name": "AUDIO", "type": "section_header"},
            {"name": "Master Volume", "type": "volume", "key": "master"},
            {"name": "SFX Volume", "type": "volume", "key": "sfx"},
            {"name": "Music Volume", "type": "volume", "key": "music"},
            {"name": "Music Boost", "type": "tristate_toggle", "key": "music_boost"},
            {"name": "DISPLAY", "type": "section_header"},
            *display,
            {"name": "NOTIFICATIONS", "type": "section_header"},
            {
                "name": "Achievement Popups",
                "type": "bool_toggle",
                "key": "show_achievement_popups",
            },
            {
                "name": "Overclock Warnings",
                "type": "dialogue_toggle",
                "key": "show_overclock_warning",
            },
            {
                "name": "System Crash Warnings",
                "type": "dialogue_toggle",
                "key": "show_system_crash_warning",
            },
            {"name": "Back", "type": "action"},
        ]
        if self.options[self.selected_option]["type"] == "section_header":
            self.reset_selection()

    def reset_selection(self) -> None:
        """Select the first option that is not a section header."""
        self.selected_option = next(
            i for i, o in enumerate(self.options) if o["type"] != "section_header"
        )

    # Layout: a header row, then two rows per option (name, value) with no gap,
    # and one blank row before each later header and before Back
    FIRST_ROW = 5  # below the box top

    def _layout(self, box_top: int) -> list[list[int]]:
        """Rows each option uses, in option order."""
        rows, y = [], box_top + self.FIRST_ROW
        for i, option in enumerate(self.options):
            kind = option["type"]
            if i > 0 and kind in ("section_header", "action"):
                y += 1  # blank row between groups
            height = 1 if kind in ("section_header", "action") else 2
            rows.append(list(range(y, y + height)))
            y += height
        return rows

    def option_rows(self, index: int, box_top: int) -> list[int]:
        """Console rows the option at index uses (name row first)."""
        return self._layout(box_top)[index]

    def option_row(self, index: int, box_top: int) -> int:
        """Console row of the option's name."""
        return self.option_rows(index, box_top)[0]

    def render(self, console: tcod.console.Console) -> None:
        """Render the settings menu."""
        if self._has_background():
            self._clear_text_areas_only(console)
        else:
            console.clear()

        # Calculate menu height - match Main Menu for consistent transitions
        menu_height = GameConfig.SCREEN_HEIGHT - 4  # Same as Main Menu (46 tiles)

        # Get UI color for decorations
        ui_color = self.settings.get_ui_color_rgb()

        # Render the right-side box using common method (match Main Menu y_offset)
        box = self._render_right_side_box(console, menu_height, ui_color, y_offset=3)

        # Title
        title = "SETTINGS"
        if box["use_background_layout"]:
            render_char_safe(
                console,
                box["center_x"] - len(title) // 2,
                box["top"] + 2,
                title,
                fg=Colors.WHITE,
                bg=Colors.BLACK,
            )
        else:
            render_char_safe(
                console,
                box["center_x"] - len(title) // 2,
                box["top"] + 2,
                title,
                fg=Colors.WHITE,
                bg=Colors.BLACK,
            )

        # Options in groups under headers (see _layout)
        for i, option in enumerate(self.options):
            color = Colors.YELLOW if i == self.selected_option else Colors.WHITE
            bg_color = (
                ColorManager.get("backgrounds", "menu_highlight")
                if i == self.selected_option
                else Colors.BLACK
            )
            option_y = self.option_row(i, box["top"])

            if box["use_background_layout"]:
                # Narrow box layout
                name_x = box["content_left"] + 1

                # Option name (no truncation needed - values are on separate lines)
                name = option["name"]

                # Section headers
                if option["type"] == "section_header":
                    render_char_safe(console, name_x, option_y, name, fg=ui_color, bg=Colors.BLACK)
                else:
                    render_char_safe(console, name_x, option_y, name, fg=color, bg=bg_color)

                # Option value
                if option["type"] == "volume":
                    volume_percent = self.settings.get_volume_percent(option["key"])
                    bar_length = 10  # Slightly longer bar for better visual
                    filled_length = int(bar_length * volume_percent / 100)

                    # Volume bar with block characters - cleaner look
                    bar = "█" * filled_length + "░" * (bar_length - filled_length)
                    # Add triangle arrows to show adjustability
                    bar_text = f"◀ {bar} ▶ {volume_percent:3d}%"
                    render_char_safe(console, name_x, option_y + 1, bar_text, fg=color, bg=bg_color)

                elif option["type"] == "toggle":
                    if option["key"] == "graphics_mode":
                        current_value = (
                            "Graphics" if self.settings.graphics_mode == "graphics" else "Classic"
                        )
                        render_char_safe(
                            console,
                            name_x,
                            option_y + 1,
                            f"< {current_value} >",
                            fg=color,
                            bg=bg_color,
                        )

                elif option["type"] == "ui_color":
                    current_value = self.settings.ui_color.capitalize()
                    # Show the color name in its actual color for preview
                    color_rgb = self.settings.get_ui_color_rgb()
                    render_char_safe(
                        console,
                        name_x,
                        option_y + 1,
                        f"< {current_value} >",
                        fg=color_rgb,
                        bg=bg_color,
                    )

                elif option["type"] == "bool_toggle":
                    # Boolean toggle (on/off)
                    is_enabled = getattr(self.settings, option["key"], True)
                    status = "ON " if is_enabled else "OFF"
                    render_char_safe(
                        console, name_x, option_y + 1, f"< {status} >", fg=color, bg=bg_color
                    )

                elif option["type"] == "tristate_toggle":
                    # Tristate: Auto/ON/OFF (for music_boost)
                    value = getattr(self.settings, option["key"], None)
                    if value is None:
                        status = "Auto"
                    elif value:
                        status = "ON"
                    else:
                        status = "OFF"
                    render_char_safe(
                        console, name_x, option_y + 1, f"< {status} >", fg=color, bg=bg_color
                    )

                elif option["type"] == "ui_scale":
                    # Map Tile Size with restart warning
                    current_value = self.settings.ui_scale.capitalize()
                    # Short text for narrow box
                    render_char_safe(
                        console,
                        name_x,
                        option_y + 1,
                        f"< {current_value} > *",
                        fg=color,
                        bg=bg_color,
                    )

                elif option["type"] == "dialogue_toggle":
                    # Get dialogue preference (default to True if not set)
                    dialogue_prefs = getattr(self.settings, "dialogue_preferences", {})
                    is_enabled = dialogue_prefs.get(option["key"], True)
                    status = "[X]" if is_enabled else "[ ]"
                    # Render on next line for narrow box (like volume controls)
                    render_char_safe(
                        console, name_x, option_y + 1, f"{status} Enabled", fg=color, bg=bg_color
                    )
            else:
                # Glyph mode - wider layout (shifted 1 left for better fit)
                # Option name
                if option["type"] == "section_header":
                    render_char_safe(
                        console,
                        box["content_left"] + 1,
                        option_y,
                        option["name"],
                        fg=ui_color,
                        bg=Colors.BLACK,
                    )
                else:
                    render_char_safe(
                        console,
                        box["content_left"] + 1,
                        option_y,
                        option["name"],
                        fg=color,
                        bg=bg_color,
                    )

                # Option value (shifted 1 more left for better margin from right edge)
                if option["type"] == "volume":
                    volume_percent = self.settings.get_volume_percent(option["key"])
                    bar_length = 16  # Wider bar for classic mode
                    filled_length = int(bar_length * volume_percent / 100)

                    # Volume bar with block characters - cleaner look
                    bar = "█" * filled_length + "░" * (bar_length - filled_length)
                    # Add triangle arrows to show adjustability
                    bar_text = f"◀ {bar} ▶ {volume_percent:3d}%"
                    render_char_safe(
                        console, box["content_left"] + 16, option_y, bar_text, fg=color, bg=bg_color
                    )

                elif option["type"] == "toggle":
                    if option["key"] == "graphics_mode":
                        current_value = (
                            "Graphics" if self.settings.graphics_mode == "graphics" else "Classic"
                        )
                        render_char_safe(
                            console,
                            box["content_left"] + 16,
                            option_y,
                            f"< {current_value} >",
                            fg=color,
                            bg=bg_color,
                        )

                elif option["type"] == "ui_color":
                    current_value = self.settings.ui_color.capitalize()
                    # Show the color name in its actual color for preview
                    color_rgb = self.settings.get_ui_color_rgb()
                    render_char_safe(
                        console,
                        box["content_left"] + 16,
                        option_y,
                        f"< {current_value} >",
                        fg=color_rgb,
                        bg=bg_color,
                    )

                elif option["type"] == "bool_toggle":
                    # Boolean toggle (on/off)
                    is_enabled = getattr(self.settings, option["key"], True)
                    status = "ON " if is_enabled else "OFF"
                    render_char_safe(
                        console,
                        box["content_left"] + 16,
                        option_y,
                        f"< {status} >",
                        fg=color,
                        bg=bg_color,
                    )

                elif option["type"] == "tristate_toggle":
                    # Tristate: Auto/ON/OFF (for music_boost)
                    value = getattr(self.settings, option["key"], None)
                    if value is None:
                        status = "Auto"
                    elif value:
                        status = "ON"
                    else:
                        status = "OFF"
                    render_char_safe(
                        console,
                        box["content_left"] + 16,
                        option_y,
                        f"< {status} >",
                        fg=color,
                        bg=bg_color,
                    )

                elif option["type"] == "ui_scale":
                    # Map Tile Size with restart warning
                    current_value = self.settings.ui_scale.capitalize()
                    render_char_safe(
                        console,
                        box["content_left"] + 16,
                        option_y,
                        f"< {current_value} > (Restart Required)",
                        fg=color,
                        bg=bg_color,
                    )

                elif option["type"] == "dialogue_toggle":
                    # Get dialogue preference (default to True if not set)
                    dialogue_prefs = getattr(self.settings, "dialogue_preferences", {})
                    is_enabled = dialogue_prefs.get(option["key"], True)
                    status = "[X]" if is_enabled else "[ ]"
                    # Render on next line (like volume controls) to avoid overlap
                    render_char_safe(
                        console,
                        box["content_left"] + 1,
                        option_y + 1,
                        f"{status} Enabled",
                        fg=color,
                        bg=bg_color,
                    )

        # Show "* Restart Required" note in graphics mode (explains the * on Map Tile Size)
        if box["use_background_layout"]:
            restart_note = "* Restart Required"
            note_x = box["center_x"] - len(restart_note) // 2
            render_char_safe(
                console,
                note_x,
                box["bottom"] - self.RESTART_NOTE_ROWS_UP,
                restart_note,
                fg=Colors.DARK_GRAY,
                bg=Colors.BLACK,
            )

        # Instructions - dynamically reflects current bindings (always at very bottom)
        instructions = get_settings_menu_help(box["use_background_layout"], self.input_mapper)
        inst_x = box["center_x"] - len(instructions) // 2
        render_char_safe(
            console,
            inst_x,
            box["bottom"] - 2,
            instructions,
            fg=Colors.LIGHT_GRAY,
            bg=Colors.BLACK,
        )

    # ========================================================================
    # BASEINPUTHANDLER ABSTRACT METHODS
    # ========================================================================

    def get_context(self):
        """Return input context for settings menu."""
        from rsp.input.actions import InputContext

        return InputContext.SETTINGS_MENU

    def execute_action(self, action) -> str:
        """Execute an InputAction and return menu command."""
        from rsp.input.actions import InputAction

        # Navigation (UP/DOWN)
        if action in (InputAction.NAVIGATE_UP, InputAction.MOVE_NORTH):
            self._navigate_skip_headers(-1)
            return ""
        elif action in (InputAction.NAVIGATE_DOWN, InputAction.MOVE_SOUTH):
            self._navigate_skip_headers(1)
            return ""

        # Value adjustment (LEFT/RIGHT for volume, toggles, etc.)
        elif action in (InputAction.NAVIGATE_LEFT, InputAction.MOVE_WEST):
            self._adjust_setting(-1)
            return ""
        elif action in (InputAction.NAVIGATE_RIGHT, InputAction.MOVE_EAST):
            self._adjust_setting(1)
            return ""

        # Confirm/Select
        elif action == InputAction.CONFIRM:
            option = self.options[self.selected_option]
            if option["type"] == "action":
                if option["name"] == "Back":
                    return "back"
            elif option["type"] in ("toggle", "bool_toggle", "dialogue_toggle"):
                # Trigger toggle with Enter/B button
                self._adjust_setting(1)
                return ""
            return ""

        # Cancel/Back
        elif action == InputAction.CANCEL:
            return "back"

        return ""

    # NOTE: handle_input() inherited from BaseInputHandler handles keyboard, gamepad, and mouse.
    # Do NOT override - the base class routes events through execute_action() correctly.
    # Confirmation dialog is handled via get_context() returning DIALOGUE and execute_action().

    def _navigate_skip_headers(self, direction: int):
        """Navigate options while skipping section headers."""
        num_options = len(self.options)

        # Move in the specified direction with wraparound
        self.selected_option = (self.selected_option + direction) % num_options

        # Skip section headers (non-selectable items)
        non_selectable_types = {"section_header"}
        attempts = 0
        while (
            self.options[self.selected_option].get("type") in non_selectable_types
            and attempts < num_options
        ):
            self.selected_option = (self.selected_option + direction) % num_options
            attempts += 1

    # ========================================================================
    # MOUSE HANDLING (override BaseMenu for confirmation dialog support)
    # ========================================================================

    def handle_mouse_motion(self, event) -> str:
        """Handle mouse motion - update selection in settings menu."""
        index = self._option_index_at(event)
        if index is not None:
            self.selected_option = index
        return ""

    def _option_index_at(self, event) -> int | None:
        """Return the selectable option index under the mouse, or None if no option is there."""
        from rsp.core.config import GameConfig

        # Check for tile coordinates (set by MenuMouseHandler.convert_to_tile_coords)
        # Prefer event.tile, fall back to event.position for test compatibility
        tile_y = None
        for attr_name in ("tile", "position"):
            if hasattr(event, attr_name):
                coord_source = getattr(event, attr_name)
                if coord_source is not None:
                    try:
                        tile_y = int(coord_source.y)
                        break
                    except (TypeError, ValueError, AttributeError):
                        continue
        if tile_y is None:
            return None

        # Calculate box dimensions the same way render() does
        menu_height = GameConfig.SCREEN_HEIGHT - 4  # Must match render() method (46 tiles)
        y_offset = 3  # Must match render() method
        layout = self._get_menu_layout_params()

        # Calculate box top (same logic as _render_right_side_box with y_offset)
        if layout["use_background_layout"]:
            box_top = y_offset - 1  # With y_offset=3, box_top = 2
        else:
            box_top = (GameConfig.SCREEN_HEIGHT - menu_height) // 2

        # The option whose rows (same layout as render()) hold the mouse
        for idx, rows in enumerate(self._layout(box_top)):
            if tile_y in rows:
                # Section headers are not selectable
                if self.options[idx]["type"] == "section_header":
                    return None
                return idx
        return None

    def handle_left_click(self, event) -> str:
        """Handle left click - activate clicked option."""
        index = self._option_index_at(event)
        if index is None:
            return ""
        self.selected_option = index

        option = self.options[self.selected_option]

        # Handle different option types
        if option["type"] == "action":
            if option["name"] == "Back":
                return "back"
        elif option["type"] == "toggle":
            # Toggle the value (same as pressing Enter)
            if option["key"] == "graphics_mode":
                current_mode = self.settings.graphics_mode
                new_mode = "graphics" if current_mode == "glyph" else "glyph"
                self.settings.set_graphics_mode(new_mode)

                # Immediately update background to reflect the change
                if self.menu_background:
                    self.menu_background.reload_if_mode_changed()
                    logging.info(
                        f"Graphics mode changed to {new_mode} via mouse - background updated"
                    )

                # Rebuild options (Particle Effects/Map Tile Size only in graphics mode)
                self._build_options()
                # Reset selection to Graphics Mode option (index 4)
                self.selected_option = min(self.selected_option, len(self.options) - 1)
        elif option["type"] == "bool_toggle":
            # Toggle boolean setting
            current_value = getattr(self.settings, option["key"], True)
            new_value = not current_value
            setattr(self.settings, option["key"], new_value)
            self.settings.save_settings()
            logging.info(f"Setting '{option['key']}' set to {new_value} via mouse")
        elif option["type"] == "tristate_toggle":
            # Cycle through Auto -> ON -> OFF -> Auto (same as keyboard)
            self._adjust_setting(1)
        elif option["type"] == "ui_scale":
            # Cycle through scales (same as keyboard)
            self._adjust_setting(1)
        elif option["type"] == "dialogue_toggle":
            # Toggle dialogue preference
            dialogue_prefs = getattr(self.settings, "dialogue_preferences", {})
            current_value = dialogue_prefs.get(option["key"], True)
            new_value = not current_value

            # Update preference
            if not hasattr(self.settings, "dialogue_preferences"):
                self.settings.dialogue_preferences = {}
            self.settings.dialogue_preferences[option["key"]] = new_value
            self.settings.save_settings()
            logging.info(f"Dialogue preference '{option['key']}' set to {new_value} via mouse")
        elif option["type"] == "ui_color":
            # UI color selector: clicking left side cycles backward, right side cycles forward
            # Determine which half of the color display was clicked
            try:
                tile_x = int(event.tile.x)
            except (TypeError, ValueError, AttributeError) as e:
                logging.debug(
                    f"Mouse event tile X coordinate conversion failed in ui_color handler: {e}"
                )
                return ""

            # Calculate color display position using actual box dimensions
            layout = self._get_menu_layout_params()

            if layout["use_background_layout"]:
                # Graphics mode - narrow box (28 chars wide)
                box_width = 28
                box_right = GameConfig.SCREEN_WIDTH - 2 - 3
                box_left = box_right - box_width
                content_left = box_left + 1
                # UI color rendered at: name_x = content_left + 1 (on second line, like volume)
                # Text format: "< ColorName >"
                color_start_x = content_left + 1
            else:
                # Glyph mode - wide box (50 chars wide)
                box_width = 50
                box_left = (GameConfig.SCREEN_WIDTH - box_width) // 2
                content_left = box_left + 2
                # UI color rendered at: content_left + 16
                # Text format: "< ColorName >"
                color_start_x = content_left + 16

            # The color text is formatted as "< ColorName >"
            # Example: "< Cyan >" has length 8
            # Get current color name to calculate width
            current_color_name = self.settings.ui_color.capitalize()
            color_display_width = len(f"< {current_color_name} >")
            color_mid = color_start_x + (color_display_width // 2)

            # Left half = previous color, right half = next color
            direction = -1 if tile_x < color_mid else 1
            self._adjust_setting(direction)
        elif option["type"] == "volume":
            # Volume sliders: clicking left side decreases, right side increases
            # (left = 0%, right = 100%)
            # Determine which half of the slider bar was clicked
            try:
                tile_x = int(event.tile.x)
            except (TypeError, ValueError, AttributeError) as e:
                logging.debug(
                    f"Mouse event tile X coordinate conversion failed in volume handler: {e}"
                )
                return ""

            # Calculate slider bar position using actual box dimensions
            # Must match the rendering code exactly
            layout = self._get_menu_layout_params()

            if layout["use_background_layout"]:
                # Graphics mode - narrow box (28 chars wide)
                box_width = 28
                box_right = GameConfig.SCREEN_WIDTH - 2 - 3
                box_left = box_right - box_width
                content_left = box_left + 1

                # Bar rendered at: name_x = content_left + 1
                # Bar text: "◀ ██████████ ▶ XXX%"
                bar_start_x = content_left + 1
                bar_length = 10  # Graphics mode bar

                # Bar content starts at bar_start_x + 2 (after "◀ ")
                bar_content_start = bar_start_x + 2
                bar_content_end = bar_content_start + bar_length - 1
                bar_mid = (bar_content_start + bar_content_end) // 2
            else:
                # Classic mode - wide box (50 chars wide)
                box_width = 50
                box_left = (GameConfig.SCREEN_WIDTH - box_width) // 2
                content_left = box_left + 2

                # Bar rendered at: content_left + 16
                # Bar text: "◀ ████████████████ ▶ XXX%"
                bar_start_x = content_left + 16
                bar_length = 16  # Classic mode bar

                # Bar content starts at bar_start_x + 2 (after "◀ ")
                bar_content_start = bar_start_x + 2
                bar_content_end = bar_content_start + bar_length - 1
                bar_mid = (bar_content_start + bar_content_end) // 2

            # Left half = decrease (toward 0%), right half = increase (toward 100%)
            direction = -1 if tile_x < bar_mid else 1
            self._adjust_setting(direction)

        return ""

    def handle_right_click(self, event) -> str:
        """Handle right click - go back."""
        return "back"

    def handle_mouse_wheel(self, event) -> str:
        """Handle mouse wheel - navigate through settings options with wraparound."""
        if not hasattr(event, "y"):
            return ""

        if event.y > 0:
            # Scroll up - move selection up (with wraparound)
            self._navigate_skip_headers(-1)
        elif event.y < 0:
            # Scroll down - move selection down (with wraparound)
            self._navigate_skip_headers(1)

        return ""

    def _adjust_setting(self, direction: int):
        """Adjust the currently selected setting."""
        option = self.options[self.selected_option]

        if option["type"] == "volume":
            current_percent = self.settings.get_volume_percent(option["key"])
            new_percent = max(0, min(100, current_percent + (direction * 5)))
            self.settings.set_volume_percent(option["key"], new_percent)

            # Update sound manager volumes immediately for live feedback
            if self.sound_manager:
                self.sound_manager.update_volumes()

                # Play a preview sound for the adjusted volume type
                import random

                try:
                    if option["key"] == "sfx":
                        # Play a random sound effect to preview volume
                        preview_sounds = [
                            "player_move",
                            "item_pickup_code",
                            "ui_menu_open",
                            "node_activate",
                            "exploit_system_hop",
                        ]
                        sound_id = random.choice(preview_sounds)
                        if sound_id in self.sound_manager.sounds:
                            self.sound_manager.play_sound(sound_id)
                    elif option["key"] == "music":
                        # Update music volume immediately (if music is playing)
                        pass  # Music volume is already updated by update_volumes()
                except Exception as e:
                    logging.debug(f"Could not play volume preview sound: {e}")

        elif option["type"] == "toggle":
            if option["key"] == "graphics_mode":
                current_mode = self.settings.graphics_mode
                new_mode = "graphics" if current_mode == "glyph" else "glyph"
                self.settings.set_graphics_mode(new_mode)

                # Immediately update background to reflect the change
                if self.menu_background:
                    self.menu_background.reload_if_mode_changed()
                    logging.info(f"Graphics mode changed to {new_mode} - background updated")

                # Rebuild options (Particle Effects/Map Tile Size only in graphics mode)
                self._build_options()
                # Keep selection valid
                self.selected_option = min(self.selected_option, len(self.options) - 1)

        elif option["type"] == "ui_color":
            # Cycle through UI colors
            colors = ["cyan", "purple", "magenta", "golden", "crimson", "azure", "emerald", "ivory"]
            current_idx = (
                colors.index(self.settings.ui_color) if self.settings.ui_color in colors else 0
            )
            new_idx = (current_idx + direction) % len(colors)
            self.settings.set_ui_color(colors[new_idx])
            logging.info(f"UI color changed to {colors[new_idx]}")

        elif option["type"] == "bool_toggle":
            # Toggle boolean setting
            current_value = getattr(self.settings, option["key"], True)
            new_value = not current_value
            setattr(self.settings, option["key"], new_value)
            self.settings.save_settings()
            logging.info(f"Setting '{option['key']}' set to {new_value}")

        elif option["type"] == "tristate_toggle":
            # Cycle through Auto -> ON -> OFF -> Auto
            current_value = getattr(self.settings, option["key"], None)
            if current_value is None:
                new_value = True  # Auto -> ON
            elif current_value:
                new_value = False  # ON -> OFF
            else:
                new_value = None  # OFF -> Auto
            self.settings.set_music_boost(new_value)

            # Update sound manager volumes immediately for live feedback
            if self.sound_manager:
                self.sound_manager.update_volumes()
            logging.info(f"Setting '{option['key']}' set to {new_value}")

        elif option["type"] == "ui_scale":
            # Cycle through Auto -> Compact -> Normal -> Auto
            scales = ["auto", "compact", "normal"]
            current_idx = (
                scales.index(self.settings.ui_scale) if self.settings.ui_scale in scales else 0
            )
            new_idx = (current_idx + direction) % len(scales)
            self.settings.set_ui_scale(scales[new_idx])
            logging.info(f"UI scale changed to {scales[new_idx]} (restart required)")

        elif option["type"] == "dialogue_toggle":
            # Toggle dialogue preference
            dialogue_prefs = getattr(self.settings, "dialogue_preferences", {})
            current_value = dialogue_prefs.get(option["key"], True)
            new_value = not current_value

            # Update preference
            if not hasattr(self.settings, "dialogue_preferences"):
                self.settings.dialogue_preferences = {}
            self.settings.dialogue_preferences[option["key"]] = new_value
            self.settings.save_settings()
