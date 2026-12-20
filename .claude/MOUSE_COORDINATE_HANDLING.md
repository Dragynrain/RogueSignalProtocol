# Mouse Coordinate Handling

## Core rule

**Never use `context.convert_event()`.** The game presents frames through its own SDL renderer (see `.claude/RENDERING_ARCHITECTURE.md`), so tcod's context cannot track the pixel-to-tile mapping. Convert manually with one of the two tools below.

## Two coordinate systems

| | Menu / UI | World (game map) |
|-|-----------|------------------|
| Result | Console tile (80x50 grid) | `Position` on the map, or `None` outside the playable area |
| Used by | Main menu, settings, graphics preview, help, achievements | Hover, clicks, look mode, targeting |
| Tool | `MenuMouseHandler.convert_to_tile_coords(event, context)` | `InputCoordinateConverter.pixel_to_world_position(...)` |
| File | `src/rsp/utils/mouse.py` | `src/rsp/input/coordinates.py` |

Keep them separate. World conversion depends on graphics mode, camera offset, status bar height and map bounds; menu conversion only needs the window size.

## Event attributes

- Raw tcod mouse events: `event.position` is the **pixel** position (tcod's current API; `event.pixel` is a deprecated alias).
- After `MenuMouseHandler.convert_to_tile_coords()`: a copy of the event with both `.tile` and `.position` set to **console tile** coordinates.

So `event.position` means pixels in in-game handlers (events are not converted there) and tiles in menu handlers (events are converted first). Know which kind of event you have.

## Menu / UI

Pattern from the main menu loop (`src/rsp/core/loop.py`, around line 614; the graphics preview loop does the same around line 330):

```python
for event in tcod.event.wait(timeout=0.1):
    if isinstance(event, (tcod.event.MouseMotion, tcod.event.MouseButtonDown)):
        converted_event = MenuMouseHandler.convert_to_tile_coords(event, context)
        if converted_event is not None:
            event = converted_event  # keep the original event if conversion fails

    if isinstance(event, tcod.event.MouseMotion):
        current_menu.handle_mouse_motion(event)
    elif isinstance(event, tcod.event.MouseButtonDown):
        action = current_menu.handle_mouse_click(event)
```

Menu handlers read `event.tile` (falling back to `event.position`); see `src/rsp/ui/menu_base.py`. `MenuMouseHandler.get_tile_coords(event)` returns `(x, y)` ints or `None`.

## World / in-game

Pattern from `src/rsp/input/gameplay.py` (`handle_mouse_motion`, around line 141; same in `src/rsp/input/modals.py` for look mode):

```python
graphics_mode = (
    self.game.settings.graphics_mode
    if hasattr(self.game, "settings") and self.game.settings is not None
    else "glyph"
)
world_pos = InputCoordinateConverter.pixel_to_world_position(
    event.position.x, event.position.y, self.renderer, self.game, graphics_mode
)
if world_pos:
    self.game.mouse_hover_world_pos = world_pos
```

`camera_offset` is an optional last argument; when omitted it is computed from game state.

## Checklist for a new mouse-enabled screen

- Menu or world coordinates? Pick the matching tool.
- Menu loops: convert with `isinstance` checks before dispatching, keep the original event on `None`.
- Works in both glyph and graphics mode, and at different window sizes.
- Clicks at the screen edges and rapid clicking do not crash.
- Existing tests: `tests/unit/test_input_mouse_handling.py`, `tests/unit/test_menu_mouse_handler.py`, `tests/integration/test_input_mouse.py`, `tests/integration/test_mouse_interaction_contexts.py`.
