"""
Tests that drive the real core/loop.py main() loop without a window.

main() runs the menu, the per-frame game loop, the victory screen and the
error screen. These tests patch only its outer boundaries:
- initialize_tcod_context: returns a fake context with no SDL renderer
- tcod.event.wait: returns scripted event batches, then Quit
- handle_menu_navigation: hands main() a real headless GameEngine, then exits
- menu background, menu sound manager, menu systems, joystick init

Everything inside the frame (real GameEngine, real InputHandler, real
GameRenderer in glyph mode) runs as in the game.
"""

import contextlib
from unittest.mock import Mock, patch

import pytest
import tcod.event

from rsp.core import loop
from rsp.core.config import GameSettings
from rsp.core.engine import GameEngine
from rsp.systems.save import SaveGameManager

K = tcod.event.KeySym

# Start with no unlocked achievements or queued popups. A popup left by an
# earlier test (a death unlocks "System Failure") would eat the first key.
pytestmark = pytest.mark.usefixtures("clean_achievement_state")

# Real classes, captured before the tests patch them on the loop module
REAL_RENDERER = loop.GameRenderer
REAL_INPUT_HANDLER = loop.InputHandler


def _key(sym):
    return tcod.event.KeyDown(scancode=0, sym=sym, mod=tcod.event.Modifier.NONE)


# Arrow key -> (dx, dy) as bound in default_bindings.json
ARROWS = {K.RIGHT: (1, 0), K.LEFT: (-1, 0), K.DOWN: (0, 1), K.UP: (0, -1)}


def _make_engine():
    """Real headless engine with no enemies and no open dialogue."""
    engine = GameEngine(headless=True, load_save=False)
    if engine.dialogue_state.is_active():
        engine.dialogue_state.close()
    engine.enemy_manager.enemies.clear()
    return engine


def _open_arrow(engine):
    """Return an arrow key whose target tile is walkable."""
    for sym, (dx, dy) in ARROWS.items():
        target = (engine.player.x + dx, engine.player.y + dy)
        if target not in engine.game_map.walls:
            return sym, (dx, dy)
    pytest.fail("player spawned with no open orthogonal neighbour")


class LoopHarness:
    """Runs loop.main() with scripted event batches."""

    def __init__(self, engine, batches, renderer_error=None):
        self.engine = engine
        self.batches = list(batches)
        self.renderer_error = renderer_error
        self.context = Mock()
        self.context.sdl_renderer = None
        self.menu_calls = []
        self.renderers = []
        self.input_handlers = []
        self.extra_waits = 0

    def _wait(self, timeout=None):
        if self.batches:
            return self.batches.pop(0)
        self.extra_waits += 1
        if self.extra_waits > 3:
            # The loop ignored Quit: fail inside the frame instead of hanging
            raise RuntimeError("main loop did not exit")
        # Script exhausted: end the run
        return [tcod.event.Quit()]

    def _menu(self, console, context, menus, settings, sound, active_session, controllers):
        self.menu_calls.append(active_session)
        if len(self.menu_calls) == 1:
            return self.engine, False
        return None, True

    def _renderer(self, settings, tile_manager=None, context=None):
        real = REAL_RENDERER(settings, tile_manager=tile_manager, context=None)
        original = real.render_game

        def render_game(console, game, context=None):
            if self.renderer_error is not None:
                raise self.renderer_error
            return original(console, game, None)

        real.render_game = Mock(side_effect=render_game)
        self.renderers.append(real)
        return real

    def _input_handler(self, game, renderer=None, controllers=None):
        handler = REAL_INPUT_HANDLER(game, renderer=renderer, controllers=controllers)
        handler.handle_mouse_motion = Mock(wraps=handler.handle_mouse_motion)
        self.input_handlers.append(handler)
        return handler

    def run(self, extra_patches=()):
        settings = GameSettings()
        settings.graphics_mode = "glyphs"

        with contextlib.ExitStack() as stack:
            p = stack.enter_context
            p(patch.object(loop, "GameSettings", return_value=settings))
            p(
                patch.object(
                    loop,
                    "initialize_tcod_context",
                    return_value=contextlib.nullcontext(self.context),
                )
            )
            p(patch("tcod.sdl.joystick.init"))
            p(patch("tcod.sdl.joystick.get_controllers", return_value=[]))
            p(patch("time.sleep"))
            p(patch.object(loop, "MenuBackground"))
            p(patch.object(loop, "SoundManager"))
            p(patch.object(loop, "initialize_game_systems", return_value={}))
            p(patch.object(loop, "handle_menu_navigation", side_effect=self._menu))
            p(patch.object(loop, "GameRenderer", side_effect=self._renderer))
            p(patch.object(loop, "InputHandler", side_effect=self._input_handler))
            p(patch("tcod.event.wait", side_effect=self._wait))
            self.log_exception = p(patch.object(loop, "log_exception"))
            self.error_screen = p(patch.object(loop, "handle_error_screen", return_value=True))
            for extra in extra_patches:
                p(extra)
            loop.main()


class TestMainLoopFrame:
    def test_key_moves_player_and_esc_saves_and_offers_resume(self):
        engine = _make_engine()
        sym, (dx, dy) = _open_arrow(engine)
        start = (engine.player.x, engine.player.y)
        start_turn = engine.turn

        harness = LoopHarness(engine, [[_key(sym)], [_key(K.ESCAPE)]])
        harness.run()

        harness.log_exception.assert_not_called()
        harness.error_screen.assert_not_called()
        assert (engine.player.x, engine.player.y) == (start[0] + dx, start[1] + dy)
        assert engine.turn == start_turn + 1
        # Glyph mode renders and presents once per frame (two frames ran)
        assert harness.renderers[0].render_game.call_count == 2
        assert harness.context.present.call_count >= 2
        # ESC with no UI open auto-saves and returns to the menu with a resumable session
        assert SaveGameManager.save_exists()
        assert harness.menu_calls == [None, engine]
        assert engine.input_handler is harness.input_handlers[0]

    def test_quit_event_saves_and_exits_without_menu(self):
        engine = _make_engine()
        harness = LoopHarness(engine, [[tcod.event.Quit()]])
        harness.run()

        harness.log_exception.assert_not_called()
        assert SaveGameManager.save_exists()
        assert len(harness.menu_calls) == 1

    def test_only_last_mouse_motion_in_a_frame_is_handled(self):
        engine = _make_engine()
        motions = [tcod.event.MouseMotion(position=(10 * i, 10 * i)) for i in range(1, 4)]
        harness = LoopHarness(engine, [motions, [tcod.event.Quit()]])
        harness.run()

        harness.log_exception.assert_not_called()
        handler = harness.input_handlers[0]
        handler.handle_mouse_motion.assert_called_once_with(motions[-1])


class TestMainLoopVictoryAndErrors:
    def test_victory_screen_returns_to_menu_without_resume(self):
        engine = _make_engine()
        engine.game_state.show_victory_screen = True
        engine.game_state.newly_unlocked_ascension = 1

        victory = Mock()
        victory.handle_input.return_value = True
        unlock = Mock()
        unlock.handle_input.return_value = True

        harness = LoopHarness(engine, [[_key(K.RETURN)], [_key(K.RETURN)]])
        harness.run(
            extra_patches=[
                patch("rsp.ui.victory.VictoryScreen", return_value=victory),
                patch("rsp.ui.menu_ascension.AscensionUnlockScreen", return_value=unlock),
            ]
        )

        harness.log_exception.assert_not_called()
        victory.render.assert_called()
        unlock.render.assert_called()
        assert engine.game_state.newly_unlocked_ascension is None
        # After victory the run is over: the menu gets no session to resume
        assert harness.menu_calls == [None, None]
        # The game frame never rendered while the victory screen was up
        assert harness.renderers[0].render_game.call_count == 0

    def test_frame_exception_is_logged_and_shows_error_screen(self):
        engine = _make_engine()
        harness = LoopHarness(engine, [], renderer_error=RuntimeError("render broke"))
        harness.run()

        harness.error_screen.assert_called_once()
        args, kwargs = harness.log_exception.call_args
        assert isinstance(args[0], RuntimeError)
        assert "Rendering failure" in args[1]
        assert kwargs.get("level") == "error"
