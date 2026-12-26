#!/usr/bin/env python3
"""
Graphics Tile Manager - Sprite Loading and Management System

Handles loading, caching, and serving PNG sprites for graphics mode rendering.
Supports transparency, dynamic scaling, and window resize handling.

Rendering Modes (mutually exclusive, selected in settings):
- GRAPHICS: PNG sprites: 64 px pixel art drawn 1:1 (48 px files in compact mode);
  older 512 px art is scaled down
- GLYPH: CP437 characters via TCOD tileset (classic console mode)

This module is only active when graphics_mode == "graphics" in settings.
In glyph mode, GlyphsMapRenderer handles all rendering instead.
"""

import json
import logging
import os

import tcod
import tcod.sdl

from rsp.core.errors import GameErrorHandler
from rsp.entities.base import Colors
from rsp.rendering.dimensions import TileDimensionCalculator
from rsp.rendering.player_ring import ring_pixels
from rsp.rendering.sprite_glow import WHITE, frame_index, glow_color, glow_pixels
from rsp.rendering.state_markers import marker_cell, marker_pixels, pip_cell, pip_pixels
from rsp.rendering.terrain_tiles import (
    BlindJoinKey,
    WallJoinKey,
    compose_blind_spot,
    compose_wall,
    pick_floor_variant,
    recolour_lit,
    scale_pixels,
    unexplored_pattern,
)
from rsp.utils.colors import ColorManager

# Fallback color when sprite color extraction fails
FALLBACK_WHITE = Colors.PURE_WHITE


class TileManager:
    """
    Centralized system for loading, caching, and serving tile graphics.

    Responsibilities:
    - Load PNG sprites from disk with transparency
    - Scale sprites to calculated tile dimensions
    - Cache textures for performance
    - Track which sprites are tintable (color_mod) vs non-tintable (outline boxes)
    - Handle window resize events (reload textures at new scale)
    - Fail-fast on missing required sprites (no silent degradation)
    """

    def __init__(self, context, settings):
        """
        Initialize TileManager with SDL context and game settings.

        Args:
            context: TCOD context with SDL renderer access
            settings: GameSettings instance with graphics_mode setting
        """
        self.context = context
        self.settings = settings

        # Texture cache: entity_name (str) -> SDL texture
        self.texture_cache: dict[str, tcod.sdl.render.Texture] = {}

        # Tintable flags: entity_name (str) -> bool
        # True = white sprite, use color_mod tinting
        # False = colored sprite, use outline boxes for status
        self.tintable_flags: dict[str, bool] = {}

        # Tile mapping: entity_name -> sprite filename
        self.tile_mappings: dict[str, dict] = {}

        # Calculated tile dimensions in pixels, and the UI scale they come from
        # ("compact" picks the *_compact art at any whole multiple)
        self.tile_width = 0
        self.tile_height = 0
        self.ui_scale = "normal"

        # Window resize tracking
        self.last_window_size: tuple[int, int] | None = None

        # Graphics directory path
        self.graphics_dir = self._get_graphics_dir()

        # Load tile mappings from JSON
        self._load_tile_mappings()

        # Calculate initial tile dimensions
        self._calculate_tile_dimensions()

    def _get_graphics_dir(self) -> str:
        """Get absolute path to graphics directory."""
        from rsp.core.file_paths import get_application_directory

        return os.path.join(str(get_application_directory()), "graphics")

    def _load_tile_mappings(self):
        """Load tile mappings from JSON configuration file."""
        mapping_file = "graphics_tiles.json"

        try:
            if not os.path.exists(mapping_file):
                if self.settings.graphics_mode == "graphics":
                    raise FileNotFoundError(
                        f"CRITICAL: Graphics mode enabled but tile mapping file not found: {mapping_file}. "
                        "Graphics mode requires graphics_tiles.json to function."
                    )
                # In glyph mode, missing config is fine - just log and return
                logging.debug(
                    f"Tile mapping file not found: {mapping_file} (not needed in glyph mode)"
                )
                return

            with open(mapping_file, encoding="utf-8") as f:
                data = json.load(f)

            # Parse mappings and tintable flags
            self.tile_mappings = data

            # Extract tintable flags for quick lookup
            self._extract_tintable_flags(data)

            logging.debug(
                f"Graphics: Loaded tile mappings - {len(self.tile_mappings)} categories, {len(self.tintable_flags)} tintable flags"
            )

        except json.JSONDecodeError as e:
            GameErrorHandler.handle_error(e, "tile_mapping_load", f"Failed to parse {mapping_file}")
        except Exception as e:
            GameErrorHandler.handle_error(e, "tile_mapping_load", "Error loading tile mappings")

    def _extract_tintable_flags(self, data: dict):
        """
        Extract tintable flags from tile mappings for quick lookup.

        Args:
            data: Tile mapping dictionary from JSON
        """
        # Process player
        if "player" in data and isinstance(data["player"], dict):
            player_data = data["player"]
            self.tintable_flags["player"] = player_data.get("tintable", False)

        # Process categories (enemies, terrain, items)
        for category in ["enemies", "terrain", "items"]:
            if category in data and isinstance(data[category], dict):
                for entity_name, entity_data in data[category].items():
                    if isinstance(entity_data, dict):
                        self.tintable_flags[entity_name] = entity_data.get("tintable", False)

    def _calculate_tile_dimensions(self):
        """
        Calculate tile pixel dimensions based on window size and grid layout.

        Delegates to TileDimensionCalculator for pure calculation logic.
        Uses effective UI scale (resolves 'auto' to compact/normal).
        """
        try:
            window_size = self._get_window_size()
            ui_scale = self.settings.get_effective_ui_scale()
            self.tile_width, self.tile_height = TileDimensionCalculator.calculate_from_window(
                window_size, self.settings.graphics_mode, ui_scale
            )
            self.ui_scale = ui_scale
            logging.debug(
                f"Graphics: Calculated tile dimensions {self.tile_width}x{self.tile_height} for window {window_size[0]}x{window_size[1]} (ui_scale={ui_scale})"
            )

        except Exception as e:
            GameErrorHandler.handle_error(
                e, "tile_dimensions", "Failed to calculate tile dimensions, using fallbacks"
            )
            # Use fallback dimensions from config
            self.tile_width, self.tile_height = TileDimensionCalculator.get_fallback_dimensions()
            self.ui_scale = "normal"
            logging.warning(f"Using fallback tile dimensions: {self.tile_width}x{self.tile_height}")

    def _get_window_size(self) -> tuple[int, int]:
        """
        Get current window pixel dimensions from SDL.

        Returns:
            Tuple of (width, height) in pixels
        """
        if hasattr(self.context, "sdl_window") and self.context.sdl_window:
            return self.context.sdl_window.size

        # Fallback to reasonable default
        logging.warning("Could not get window size from context, using default 800x600")
        return (800, 600)

    def load_tile(self, entity_name: str) -> tcod.sdl.render.Texture | None:
        """
        Load a tile sprite from disk, scale it, and create SDL texture.

        This method:
        1. Looks up sprite filename from tile_mappings
        2. Loads PNG file with PIL (preserves alpha channel)
        3. Scales to the tile size (scale_pixels: unchanged at native size)
        4. Uploads to SDL as RGBA texture
        5. Sets blend mode for transparency

        Args:
            entity_name: Name of entity (e.g., "player", "Scanner", "floor")

        Returns:
            SDL texture if successful, None if failed
        """
        # Look up sprite filename
        sprite_file = self._get_sprite_filename(entity_name)
        if not sprite_file:
            logging.debug(f"No sprite mapping for entity: {entity_name}")
            return None

        # Build full file path
        filepath = os.path.join(self.graphics_dir, sprite_file)

        if not os.path.exists(filepath):
            logging.warning(f"Sprite file not found: {filepath}")
            return None

        try:
            pixels = self._load_pixels(sprite_file, self.tile_width, self.tile_height)
            texture = self._upload(pixels)
            if texture is not None:
                logging.debug(
                    f"Graphics: Loaded sprite '{entity_name}' from {sprite_file} ({self.tile_width}x{self.tile_height}px)"
                )
            return texture

        except Exception as e:
            GameErrorHandler.handle_error(e, "sprite_load", f"Failed to load sprite {filepath}")
            return None

    def _load_pixels(self, sprite_file: str, width: int, height: int):
        """Load a sprite file as an RGBA array of the given size (see scale_pixels)."""
        from PIL import Image

        with Image.open(os.path.join(self.graphics_dir, sprite_file)) as image:
            return scale_pixels(image, width, height)

    def _upload(self, pixels) -> tcod.sdl.render.Texture | None:
        """Upload an RGBA array as an SDL texture with alpha blending."""
        renderer = self.context.sdl_renderer
        if not renderer:
            logging.error("SDL renderer not available")
            return None
        texture = renderer.upload_texture(pixels)
        texture.blend_mode = tcod.sdl.render.BlendMode.BLEND
        return texture

    def _is_compact_size(self) -> bool:
        """True when tiles are the compact size or a whole multiple of it
        (TileDimensionCalculator.pixel_scale), so *_compact files apply. Taken
        from the UI scale: a size such as 192 is a multiple of both."""
        return self.ui_scale == "compact"

    def _file_for(self, entry: dict, key: str = "file") -> str:
        """The entry's file for the current tile size: key_compact in compact mode if given."""
        if self._is_compact_size() and f"{key}_compact" in entry:
            return entry[f"{key}_compact"]
        return entry[key]

    def floor_variant_files(self) -> list[str]:
        """Floor variant files for the current tile size (empty if none configured)."""
        floor = self.tile_mappings.get("terrain", {}).get("floor", {})
        return [self._file_for(v) for v in floor.get("variants", [])]

    def get_floor_tile(self, x: int, y: int) -> tcod.sdl.render.Texture | None:
        """Floor texture for map position (x, y): a weighted variant if configured."""
        floor = self.tile_mappings.get("terrain", {}).get("floor", {})
        variants = floor.get("variants")
        if not variants:
            return self.get_tile("floor")
        index = pick_floor_variant(x, y, [v["weight"] for v in variants])
        cache_key = f"floor#{index}"
        if cache_key not in self.texture_cache:
            pixels = self._load_pixels(
                self._file_for(variants[index]), self.tile_width, self.tile_height
            )
            self.texture_cache[cache_key] = self._upload(pixels)
        return self.texture_cache[cache_key]

    def mood(self, network_name: str) -> dict:
        """The look of a network (moods in graphics_tiles.json): terrain_tint and
        edge_color. Fails fast on a network with no mood."""
        return self.tile_mappings["moods"][network_name]

    def wall_pixels(self, key: WallJoinKey, edge_color=None):
        """Wall tile pixels for a join key: top, face strip and lit edges (see
        compose_wall), the edges in edge_color or the configured one."""
        wall = self.tile_mappings["terrain"]["wall"]
        if edge_color is None:
            edge_color = wall["edge_color"]
        top = self._load_pixels(self._file_for(wall), self.tile_width, self.tile_height)
        if "face" not in wall:
            return top
        from PIL import Image

        face_file = self._file_for(wall, "face")
        with Image.open(os.path.join(self.graphics_dir, face_file)) as image:
            face_height = max(1, round(image.height * self.tile_width / image.width))
            face = scale_pixels(image, self.tile_width, min(face_height, self.tile_height))
        # The face strip's lit band is drawn in the default edge colour: a
        # network's own edge colour recolours it too.
        face = recolour_lit(face, wall["edge_color"], edge_color)
        return compose_wall(top, face, key, edge_color)

    def glow_margin(self) -> int:
        """Pixels a glow reaches past its tile on every side (glow.margin of the tile width)."""
        return round(self.tile_width * self.tile_mappings["glow"]["margin"])

    def glow_pixels(self, entity_name: str, white: bool = False):
        """Glow pixels for a sprite (see sprite_glow.glow_pixels): in the sprite's
        colour, or white for a tintable sprite or when white is asked for (an
        enemy's halo tinted by its alert state), which takes its tint at draw time."""
        sprite_file = self._get_sprite_filename(entity_name)
        if not sprite_file:
            raise RuntimeError(f"No sprite mapping for glow: {entity_name}")
        return self.file_glow_pixels(sprite_file, white or self.is_tintable(entity_name))

    def file_glow_pixels(self, sprite_file: str, white: bool = False):
        """Glow pixels for any sprite file: in its own colour, or white."""
        sprite = self._load_pixels(sprite_file, self.tile_width, self.tile_height)
        glow = self.tile_mappings["glow"]
        return glow_pixels(
            sprite,
            WHITE if white else glow_color(sprite),
            margin=self.glow_margin(),
            sigma=self.tile_width * glow["sigma"],
            peak_alpha=glow["peak_alpha"],
        )

    def get_glow(self, entity_name: str, white: bool = False) -> tcod.sdl.render.Texture | None:
        """Glow texture for a sprite, built once and cached; drawn with additive blending.
        white gives the white version, for a halo tinted at draw time."""
        cache_key = f"glow#{entity_name}#white" if white else f"glow#{entity_name}"
        if cache_key not in self.texture_cache:
            texture = self._upload(self.glow_pixels(entity_name, white=white))
            if texture is not None:
                texture.blend_mode = tcod.sdl.render.BlendMode.ADD
            self.texture_cache[cache_key] = texture
        return self.texture_cache[cache_key]

    def get_state_marker(self, kind: str) -> tcod.sdl.render.Texture | None:
        """Badge for an enemy state (state_markers.py), built once and cached."""
        cache_key = f"marker#{kind}"
        if cache_key not in self.texture_cache:
            scale = self.tile_mappings["overlays"]["state_markers"]["scale"]
            cell = marker_cell(self.tile_height, scale)
            color = ColorManager.get_enemy_state_color(kind)
            self.texture_cache[cache_key] = self._upload(marker_pixels(kind, cell, color))
        return self.texture_cache[cache_key]

    def get_player_ring(self) -> tcod.sdl.render.Texture | None:
        """The ring under the player (player_ring.py), built once and cached."""
        if "player_ring" not in self.texture_cache:
            cfg = self.tile_mappings["overlays"]["player_ring"]
            self.texture_cache["player_ring"] = self._upload(ring_pixels(self.tile_width, cfg))
        return self.texture_cache["player_ring"]

    def get_code_pips(self, color_name: str) -> tcod.sdl.render.Texture | None:
        """Pips for a code hack colour (state_markers.py), built once and cached."""
        cache_key = f"pips#{color_name}"
        if cache_key not in self.texture_cache:
            scale = self.tile_mappings["overlays"]["code_pips"]["scale"]
            pixels = pip_pixels(color_name, pip_cell(self.tile_height, scale))
            self.texture_cache[cache_key] = self._upload(pixels)
        return self.texture_cache[cache_key]

    def get_unexplored_tile(self, x: int, y: int) -> tcod.sdl.render.Texture | None:
        """Faint static for an unexplored map tile at (x, y): one of a few
        variants, picked by position so the pattern does not visibly repeat."""
        cfg = self.tile_mappings["unexplored"]
        index = pick_floor_variant(x, y, [1] * cfg["variants"])
        cache_key = f"unexplored#{index}"
        if cache_key not in self.texture_cache:
            pixels = unexplored_pattern(
                self.tile_width, self.tile_height, cfg["base"], cfg["dot"], cfg["density"], index
            )
            self.texture_cache[cache_key] = self._upload(pixels)
        return self.texture_cache[cache_key]

    def blind_pixels(self, key: BlindJoinKey):
        """Blind spot pixels for a join key: dithered into the plain floor on each
        open side, over edge_band of the tile width (see compose_blind_spot)."""
        terrain = self.tile_mappings["terrain"]
        blind_cfg = terrain["blind_spot"]
        blind = self._load_pixels(self._file_for(blind_cfg), self.tile_width, self.tile_height)
        if not any(key):
            return blind
        floor = self._load_pixels(
            self._file_for(terrain["floor"]), self.tile_width, self.tile_height
        )
        band = max(1, round(self.tile_width * blind_cfg["edge_band"]))
        return compose_blind_spot(blind, floor, key, band)

    def get_blind_tile(self, key: BlindJoinKey) -> tcod.sdl.render.Texture | None:
        """Blind spot texture for a join key, built once per key and cached."""
        cache_key = f"blind#{''.join('1' if k else '0' for k in key)}"
        if cache_key not in self.texture_cache:
            self.texture_cache[cache_key] = self._upload(self.blind_pixels(key))
        return self.texture_cache[cache_key]

    def get_wall_tile(self, key: WallJoinKey, edge_color=None) -> tcod.sdl.render.Texture | None:
        """Wall texture for a join key and edge colour, built once and cached."""
        edge = "" if edge_color is None else "#" + "-".join(str(c) for c in edge_color)
        cache_key = f"wall#{''.join('1' if k else '0' for k in key)}{edge}"
        if cache_key not in self.texture_cache:
            self.texture_cache[cache_key] = self._upload(self.wall_pixels(key, edge_color))
        return self.texture_cache[cache_key]

    def _entity_entry(self, entity_name: str) -> dict | None:
        """The graphics_tiles.json entry for a sprite name (player, or a key in
        enemies, items or special), or None."""
        if entity_name == "player":
            return self.tile_mappings.get("player")
        for category in ("enemies", "items", "special"):
            entry = self.tile_mappings.get(category, {}).get(entity_name)
            if isinstance(entry, dict):
                return entry
        return None

    def get_animated_tile(self, entity_name: str, t: float, x: int, y: int):
        """The idle frame to draw for a sprite at time t, its phase set by (x, y)
        (sprite_glow.frame_index), or its static tile when it has no frames."""
        entry = self._entity_entry(entity_name)
        if not entry or "frames" not in entry:
            return self.get_tile(entity_name)
        files = entry["frames_compact"] if self._is_compact_size() else entry["frames"]
        index = frame_index(t, len(files), entry["frame_fps"], x, y)
        cache_key = f"frame#{entity_name}#{index}"
        if cache_key not in self.texture_cache:
            pixels = self._load_pixels(files[index], self.tile_width, self.tile_height)
            self.texture_cache[cache_key] = self._upload(pixels)
        return self.texture_cache[cache_key]

    def _get_sprite_filename(self, entity_name: str) -> str | None:
        """
        Look up sprite filename for an entity from tile mappings.

        Args:
            entity_name: Name of entity

        Returns:
            Sprite filename (e.g., "player01.png") or None if not found
        """
        # Check if it's the player
        if entity_name == "player" and "player" in self.tile_mappings:
            player_data = self.tile_mappings["player"]
            if isinstance(player_data, dict) and "file" in player_data:
                return self._file_for(player_data)

        # Check each category (enemies, terrain, items, special)
        for category in ["enemies", "terrain", "items", "special"]:
            if category in self.tile_mappings:
                category_data = self.tile_mappings[category]
                if isinstance(category_data, dict):
                    # Try exact match first
                    if entity_name in category_data:
                        entity_data = category_data[entity_name]
                        if isinstance(entity_data, dict) and "file" in entity_data:
                            return self._file_for(entity_data)

                    # Try case-insensitive match (for enemy types like "scanner" vs "Scanner")
                    for key in category_data.keys():
                        if key.lower() == entity_name.lower():
                            entity_data = category_data[key]
                            if isinstance(entity_data, dict) and "file" in entity_data:
                                logging.debug(
                                    f"Graphics: Found sprite via case-insensitive match: {entity_name} -> {key}"
                                )
                                return self._file_for(entity_data)

                        # Special case for admin -> Admin Avatar
                        if entity_name.lower() == "admin" and key == "Admin Avatar":
                            entity_data = category_data[key]
                            if isinstance(entity_data, dict) and "file" in entity_data:
                                logging.debug("Graphics: Found sprite for admin -> Admin Avatar")
                                return self._file_for(entity_data)

        return None

    def get_tile(
        self, entity_name: str, fail_silently: bool = False
    ) -> tcod.sdl.render.Texture | None:
        """
        Get tile texture for an entity (cached or load on-demand).

        Uses lazy loading: sprites are loaded on first access and cached.

        Args:
            entity_name: Name of entity
            fail_silently: If False, raise exception on missing textures (default)
                          If True, return None for backwards compatibility

        Returns:
            SDL texture if available, None if no sprite or load failed (only if fail_silently=True)

        Raises:
            RuntimeError: If texture cannot be loaded and fail_silently=False
        """
        # Check cache first
        if entity_name in self.texture_cache:
            cached = self.texture_cache[entity_name]
            if cached is None and not fail_silently:
                raise RuntimeError(f"Failed to load required texture: {entity_name}")
            return cached

        # Not in cache - try to load
        texture = self.load_tile(entity_name)

        # Cache result (even if None, to avoid repeated load attempts)
        self.texture_cache[entity_name] = texture

        # Fail fast on missing critical textures
        if texture is None and not fail_silently:
            raise RuntimeError(f"Failed to load required texture: {entity_name}")

        return texture

    def is_tintable(self, entity_name: str) -> bool:
        """
        Check if sprite should use color_mod tinting or outline boxes.

        Args:
            entity_name: Name of entity

        Returns:
            True if sprite should use color_mod (white base sprite)
            False if sprite should use outline boxes (colored base sprite)
        """
        return self.tintable_flags.get(entity_name, False)

    def has_sprite(self, entity_name: str) -> bool:
        """
        Check if entity has a sprite available.

        Args:
            entity_name: Name of entity

        Returns:
            True if sprite is mapped and available
        """
        return self._get_sprite_filename(entity_name) is not None

    def extract_sprite_colors(self, entity_name: str, num_colors: int = 5) -> list:
        """
        Extract representative colors from a sprite for particle effects.

        Samples colors from different regions of the sprite to create a
        varied color palette for particle explosions.

        Args:
            entity_name: Name of entity to extract colors from
            num_colors: Number of colors to sample (default: 5)

        Returns:
            List of RGB tuples [(r, g, b), ...], or fallback white if extraction fails
        """
        # Look up sprite filename
        sprite_file = self._get_sprite_filename(entity_name)
        if not sprite_file:
            # This is an error in graphics mode - every enemy should have a sprite
            logging.error(f"MISSING SPRITE: No sprite mapping for entity '{entity_name}'")
            return [FALLBACK_WHITE]

        # Build full file path
        filepath = os.path.join(self.graphics_dir, sprite_file)

        if not os.path.exists(filepath):
            # Missing sprite file is a content error
            logging.error(f"MISSING SPRITE FILE: {filepath}")
            return [FALLBACK_WHITE]

        try:
            import numpy as np
            from PIL import Image

            # Load sprite image
            pil_image = Image.open(filepath)

            # Convert to RGBA if not already
            if pil_image.mode != "RGBA":
                pil_image = pil_image.convert("RGBA")

            # Convert to numpy array
            pixels = np.array(pil_image, dtype=np.uint8)

            # Get dimensions
            height, width = pixels.shape[:2]

            # Sample colors from random points across the sprite
            colors = []
            attempts = 0
            max_attempts = 100  # Try lots of samples to find good colors

            # Color extraction thresholds (tuned for typical game sprites)
            ALPHA_MIN = 200  # Skip semi-transparent pixels (0-255 scale)
            BRIGHTNESS_MIN = 200  # Skip the dark outline (R+G+B sum, max 765)
            SATURATION_MIN = 30  # Skip grays (max-min channel difference)
            EDGE_MARGIN = 0.1  # Avoid edge artifacts (10% border)

            # Sample random points until we get enough good colors
            while len(colors) < num_colors and attempts < max_attempts:
                attempts += 1

                # Random point, avoiding edges
                x = np.random.randint(int(width * EDGE_MARGIN), int(width * (1 - EDGE_MARGIN)))
                y = np.random.randint(int(height * EDGE_MARGIN), int(height * (1 - EDGE_MARGIN)))

                # Get pixel color (RGBA)
                pixel = pixels[y, x]
                r, g, b, a = (int(c) for c in pixel)  # plain ints: uint8 sums wrap round

                # Skip transparent/semi-transparent pixels
                if a < ALPHA_MIN:
                    continue

                # Skip very dark pixels (likely background or shadows)
                brightness = r + g + b
                if brightness < BRIGHTNESS_MIN:
                    continue

                # Skip pure black pixels
                if r == 0 and g == 0 and b == 0:
                    continue

                # Skip very desaturated colors (grays)
                max_channel = max(r, g, b)
                min_channel = min(r, g, b)
                if max_channel > 0 and (max_channel - min_channel) < SATURATION_MIN:
                    continue

                # Good color found!
                color = (r, g, b)
                if color not in colors:  # Avoid duplicates
                    colors.append(color)

            # If we didn't get enough colors from sampling points, calculate average
            if len(colors) < 3:
                # Calculate average color from all bright visible pixels
                alpha_channel = pixels[:, :, 3]
                visible_mask = alpha_channel > 200

                if np.any(visible_mask):
                    visible_pixels = pixels[visible_mask]
                    # Filter to only bright pixels
                    brightness = (
                        visible_pixels[:, 0].astype(int)
                        + visible_pixels[:, 1].astype(int)
                        + visible_pixels[:, 2].astype(int)
                    )
                    bright_mask = brightness > 150

                    if np.any(bright_mask):
                        bright_pixels = visible_pixels[bright_mask]
                        avg_r = int(np.mean(bright_pixels[:, 0]))
                        avg_g = int(np.mean(bright_pixels[:, 1]))
                        avg_b = int(np.mean(bright_pixels[:, 2]))
                        colors.append((avg_r, avg_g, avg_b))

            # Ensure we have at least one color
            if not colors:
                logging.debug(
                    f"[COLOR EXTRACT] No bright colors found for {entity_name}, using fallback bright color"
                )
                # Use a bright fallback color instead of white
                colors = [(200, 150, 255)]  # Light purple fallback
            else:
                logging.debug(
                    f"[COLOR EXTRACT] Got {len(colors)} colors for {entity_name}: {colors}"
                )

            return colors

        except Exception as e:
            GameErrorHandler.handle_error(
                e, "color_extract", f"Failed to extract colors from sprite {filepath}"
            )
            return [FALLBACK_WHITE]

    def check_and_handle_resize(self) -> bool:
        """
        Check if window was resized and reload textures if the tile size changed.

        Tile size moves in whole-number steps (TileDimensionCalculator), so
        any size change recalculates it (cheap arithmetic), and textures are
        dropped only when the tile size or UI scale really changed: a resize
        just over a step boundary reloads, a large one within a step does not.

        Returns:
            True if textures were reloaded, False otherwise
        """
        current_size = self._get_window_size()

        if self.last_window_size is None:
            self.last_window_size = current_size
            return False
        if current_size == self.last_window_size:
            return False
        self.last_window_size = current_size

        old = (self.tile_width, self.tile_height, self.ui_scale)
        self._calculate_tile_dimensions()
        if (self.tile_width, self.tile_height, self.ui_scale) == old:
            return False
        self._reload_all_textures(current_size, old[:2])
        return True

    def _reload_all_textures(self, new_window_size: tuple[int, int], old_size: tuple[int, int]):
        """
        Drop all cached textures after the tile size changed.

        Args:
            new_window_size: New window dimensions (width, height) in pixels
            old_size: Tile size before the change
        """
        new_size = (self.tile_width, self.tile_height)

        # Get list of entities that were loaded
        loaded_entities = [
            name for name, texture in self.texture_cache.items() if texture is not None
        ]

        logging.debug(
            f"Graphics: Window resize {new_window_size[0]}x{new_window_size[1]}px - reloading {len(loaded_entities)} textures (tile size {old_size[0]}x{old_size[1]} -> {new_size[0]}x{new_size[1]})"
        )

        # Clear cache (textures will be garbage collected)
        self.texture_cache.clear()

        # Lazy reload - textures will reload on next get_tile() call
        # We don't reload immediately to avoid hitching

    def preload_common_tiles(self):
        """
        Preload sprites and halos to avoid first-access hitching.

        Called after game initialization in graphics mode. Loads the player,
        terrain, every enemy (with its own halo and the white one tinted by
        alert state) and every pickup (with the white halo tinted pale), so
        the first crowded room does not build them all in one frame.
        """
        if self.settings.graphics_mode != "graphics":
            return

        def names(category: str) -> list[str]:
            return [n for n in self.tile_mappings.get(category, {}) if not n.startswith("_")]

        loaded = 0
        for entity_name in ["player", "floor", "wall", *names("enemies"), *names("items")]:
            if self.get_tile(entity_name):
                loaded += 1
        self.get_glow("player")
        self.get_glow("player", white=True)
        for enemy in names("enemies"):
            self.get_glow(enemy)
            self.get_glow(enemy, white=True)
        for item in names("items"):
            self.get_glow(item, white=True)

        logging.debug(f"Graphics: Preloaded {loaded} tiles and their halos")

    def cleanup(self):
        """Free all cached textures and reset state."""
        self.texture_cache.clear()
        self.last_window_size = None

    def get_stats(self) -> dict[str, int]:
        """
        Get statistics about tile manager state (for debugging).

        Returns:
            Dictionary with stats (cached_textures, mappings, etc.)
        """
        cached_count = sum(1 for texture in self.texture_cache.values() if texture is not None)

        return {
            "cached_textures": cached_count,
            "total_cache_entries": len(self.texture_cache),
            "mappings_loaded": len(self.tile_mappings),
            "tintable_flags": len(self.tintable_flags),
            "tile_width": self.tile_width,
            "tile_height": self.tile_height,
        }
