# TCOD Project-Specific Patterns

For generic python-tcod API questions, invoke the `tcod` skill. This doc covers how this project uses tcod.

## Array indexing: [y, x] vs (x, y)

Console arrays are indexed `[y, x]`; console methods take `(x, y)`.

```python
console = tcod.console.Console(80, 50)
console.rgba["bg"][y, x]          # shape (50, 80), [y, x] order
console.print(10, 5, "text")       # (x, y) order
console.print(x=10, y=5, text="text", fg=(255, 255, 255))
```

Prefer `CoordinateHelpers` (below) over raw array access; it takes `(x, y)` and indexes `[y, x]` internally.

## Pathfinding: (y, x) and the start position

`tcod.path.Pathfinder` uses `(y, x)` for roots, goals and results, and `path_to()` **includes the start position at `path[0]`**.

```python
graph = tcod.path.SimpleGraph(cost=cost_map, cardinal=2, diagonal=3)
pathfinder = tcod.path.Pathfinder(graph)
pathfinder.add_root((start.y, start.x))
path = pathfinder.path_to((goal.y, goal.x))

if len(path) > 1:
    next_y, next_x = path[1]   # path[0] is the start - skip it
    dx, dy = next_x - start.x, next_y - start.y
```

Passing `(x, y)` paths across a transposed map (through walls). Using `path[0]` gives `dx = dy = 0`, so entities never move. Real implementation: `PathfindingHelper` in `src/rsp/level/pathfinding.py` (returns the path only when `len(path) > 1`).

## Coordinate systems

1. Console characters - 80x50, text and UI
2. Viewport grid - see `.claude/RENDERING_ARCHITECTURE.md` (graphics-mode size depends on window size and tile scale)
3. SDL pixels - sprite rects

## Mouse

Never use `context.convert_event()`. See `.claude/MOUSE_COORDINATE_HANDLING.md`.

## Console transparency (graphics mode)

The console is drawn as a texture over SDL sprites, so its alpha channel decides what shows through. Do not rely on `console.print()` or `console.draw_rect()` to restore alpha; set it explicitly.

**Dialogues:** use `UnifiedRenderer.render(console, dialogue, dialogue_state, mouse_tile_x, mouse_tile_y)` from `src/rsp/ui/dialogue.py`; it handles alpha (see the call in `src/rsp/rendering/core.py`).

**Other UI:**

```python
from rsp.rendering.coordinates import CoordinateHelpers

CoordinateHelpers.set_alpha_region(console, x=0, y=0, width=console.width, height=console.height, alpha=0)
console.print(10, 5, "Status", fg=(255, 255, 255), bg=(0, 0, 0))
CoordinateHelpers.set_alpha_region(console, x=9, y=4, width=20, height=3, alpha=255)
```

## CoordinateHelpers (`src/rsp/rendering/coordinates.py`)

```python
from rsp.rendering.coordinates import CoordinateHelpers

# Top-left corner for a centered box: (box_width, box_height, console_width, console_height)
x, y = CoordinateHelpers.center_box(40, 20, 80, 50)   # -> (20, 15)

# Fit a rect inside bounds -> (x, y, width, height)
CoordinateHelpers.clamp_bounds(x, y, width, height, max_width, max_height)

# Alpha for a region, (x, y) order
CoordinateHelpers.set_alpha_region(console, x=10, y=5, width=30, height=15, alpha=255)

# Pixel <-> console character
CoordinateHelpers.pixel_to_char_coords(pixel_x, pixel_y, window_width, window_height)
CoordinateHelpers.char_to_pixel_coords(console_x=10, console_y=5, window_width=1920, window_height=1080)

# Pixel -> sprite grid (graphics mode)
CoordinateHelpers.pixel_to_sprite_grid(pixel_x, pixel_y, sprite_tile_width, sprite_tile_height)
```
