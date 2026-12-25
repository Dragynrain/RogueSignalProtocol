# Rendering Architecture

Graphics mode composites SDL textures and the tcod console using `tcod.render.SDLConsoleRender`.

## Setup

`src/rsp/core/loop.py` (context creation, around line 150):

```python
from tcod import render as tcod_render
atlas = tcod_render.SDLTilesetAtlas(context.sdl_renderer, tileset)
console_render = tcod_render.SDLConsoleRender(atlas)
context.console_render = console_render  # None if the SDL renderer is unavailable
```

## Layers (graphics mode)

1. **Backgrounds** (menus only) - SDL texture, drawn first
2. **Sprites** - SDL textures (terrain, entities, overlays)
3. **Console** - rendered to a texture with `context.console_render.render(console)`, copied on top; transparent regions let sprites show through
4. **Particles** - over the console, unless a dialogue is open (then under it)

The frame ends with `context.sdl_renderer.present()` (`src/rsp/rendering/core.py`, `_render_main_game_screen` and overlay screens).

## `context.present()` rule

`context.present(console)` clears the SDL backbuffer and draws only the console, so it **must not be used in a graphics-mode frame** that has sprites or backgrounds; it would wipe them.

It is still used where there is nothing to composite:

- Glyph mode game frame (`src/rsp/core/loop.py`, main loop)
- `render_with_sdl_background()` fallback when there is no SDL renderer, no `console_render`, or no background and no sprites (`src/rsp/core/loop.py`)
- Graphics preview in glyph mode, the error screen (`handle_error_screen`), the font test screen (`src/rsp/rendering/font_loader.py`), and the fatal error screen in `src/rsp/core/file_paths.py`

For menus, call `render_with_sdl_background(context, console, background, sprites_callback)`; it picks the right path.

## Layer 1: menu backgrounds

`src/rsp/ui/menu_background.py` (`MenuBackground`):
- Picks a random file from `graphics/main_menu/` named `main_menu_NN.png` (zero padded: `main_menu_01.png` ...)
- Loads with PIL, uploads with `renderer.upload_texture(pixels)`, draws with aspect ratio preserved

## Layer 2: sprites

`src/rsp/rendering/graphics.py`, tiles from `src/rsp/rendering/tiles.py` (`TileManager`).

**Tile size** (`TileDimensionCalculator`, `src/rsp/rendering/dimensions.py`):
- Base size from `game_rules.json` `rendering.tile_size_normal` (64) or `rendering.tile_size_compact` (48), by `ui_scale`
- Multiplied by an integer `pixel_scale(window_width, window_height)`: `max(1, min(w // base_w, h // base_h))` with `rendering.tile_scale_window` as the base window
- `scale_pixels()` (`src/rsp/rendering/terrain_tiles.py`) resizes sprites: unchanged at native size, nearest neighbour for small pixel art, Lanczos for large sources
- Terrain: walls joined to neighbours and floor variants chosen by position (`src/rsp/rendering/terrain_tiles.py`)

**Viewport size is not fixed.** In graphics mode `GameConfig.VIEWPORT_WIDTH()` / `VIEWPORT_HEIGHT()` (`src/rsp/core/config.py`) compute how many tiles fit: the game area is `(SCREEN_WIDTH - LOG_WIDTH) / SCREEN_WIDTH` of the window width divided by the tile size; the height is the rows above the bottom panel (`PANEL_Y / SCREEN_HEIGHT` of the window) divided by the tile size, less the status bar's sprite rows (the map starts one whole tile down). In glyph mode they return console character counts (55x44). Use `MapRendererBase.viewport_size()` in renderers and `InputCoordinateConverter.viewport_size()` for input, never the no-argument forms, which return 55x44.

**Sprite positioning** (`src/rsp/rendering/base.py`):

```python
def _grid_to_pixel(self, screen_x, screen_y):
    pixel_x = screen_x * self.tile_manager.tile_width
    pixel_y = screen_y * self.tile_manager.tile_height
    return (pixel_x, pixel_y)

# _get_tile_rect(screen_x, screen_y) -> (px, py, tile_width, tile_height)
```

In-game sprites use `_grid_to_pixel` / `_get_tile_rect` (tile-sized grid). Menu sprites use `_console_to_pixels` (window pixels per console character). Do not mix them.

## Layer 3: console overlay

80x50 console. In graphics mode the main game screen (`src/rsp/rendering/core.py`) sets the whole console to alpha 0, then sets the status bar, bottom panel and message log back to 255, so sprites show through the viewport; overlay screens (inventory, help, lore) stay opaque on purpose. Use `CoordinateHelpers.set_alpha_region()` (`src/rsp/rendering/coordinates.py`) for transparency, see `.claude/TCOD_GUIDE.md`.

## Coordinate systems - do not mix

1. Console characters (80x50) - text and UI
2. Viewport grid - glyph mode 55x44 characters, graphics mode computed from window size (above)
3. SDL pixels - sprite rects

## Related

- `.claude/TCOD_GUIDE.md` - CoordinateHelpers, transparency
- `.claude/MOUSE_COORDINATE_HANDLING.md` - pixel to tile / world conversion
- `src/rsp/rendering/core.py` - frame pipeline; `graphics.py` - sprites; `glyphs.py` - glyph mode; `ui.py` - UI rendering
