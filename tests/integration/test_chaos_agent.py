#!/usr/bin/env python3
"""
Chaos Agent - Keyboard Fuzzing to Find Crashes

A true chaos agent that randomly presses ANY valid game keys with random modifiers
and hold durations. This is "monkey on a typewriter" testing - great for finding
edge cases, race conditions, and unexpected state transitions.

Safety: This agent runs in headless mode and only simulates game input through
the input handler. It cannot:
- Send OS-level keyboard events
- Execute shell commands
- Close the application window (no window in headless mode)
- Escape the Python process

What it DOES do:
- Press random valid game keys (movement, exploits, inventory, help, etc.)
- Hold keys for random durations (simulating key repeats)
- Use random modifiers (shift, ctrl, shift+ctrl)
- Try to break the game by finding unexpected input sequences
"""

import os
import random
import sys

import pytest
import tcod.event

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from tests.test_agent import GameTestAgent


class ChaosAgent:
    """
    True chaos agent that fuzzes keyboard input to find crashes.

    Simulates a monkey randomly pressing keys on the keyboard, including:
    - All movement keys (WASD, arrows, numpad)
    - Exploit keys (1-5)
    - UI toggles (I, L, F, V, H, ?)
    - Wait/rest keys (Space, Period)
    - Escape key
    - Random modifiers (Shift, Ctrl, Shift+Ctrl)

    This is MUCH more aggressive than the drunk agent - it tries EVERYTHING.
    """

    # All valid game keys (safe to test)
    GAME_KEYS = [
        # Movement - WASD
        tcod.event.KeySym.W,
        tcod.event.KeySym.A,
        tcod.event.KeySym.S,
        tcod.event.KeySym.D,
        tcod.event.KeySym.Q,
        tcod.event.KeySym.E,
        tcod.event.KeySym.Z,
        tcod.event.KeySym.C,
        # Movement - Arrows
        tcod.event.KeySym.UP,
        tcod.event.KeySym.DOWN,
        tcod.event.KeySym.LEFT,
        tcod.event.KeySym.RIGHT,
        # Movement - Numpad
        tcod.event.KeySym.KP_8,
        tcod.event.KeySym.KP_2,
        tcod.event.KeySym.KP_4,
        tcod.event.KeySym.KP_6,
        tcod.event.KeySym.KP_7,
        tcod.event.KeySym.KP_9,
        tcod.event.KeySym.KP_1,
        tcod.event.KeySym.KP_3,
        tcod.event.KeySym.KP_5,  # Wait/center
        # Exploit keys
        tcod.event.KeySym.N1,
        tcod.event.KeySym.N2,
        tcod.event.KeySym.N3,
        tcod.event.KeySym.N4,
        tcod.event.KeySym.N5,
        # UI toggles
        tcod.event.KeySym.I,  # Inventory
        tcod.event.KeySym.L,  # Look mode
        tcod.event.KeySym.F,  # Lore/fragments
        tcod.event.KeySym.V,  # Achievements
        tcod.event.KeySym.SLASH,  # Help (with shift)
        # Wait/rest
        tcod.event.KeySym.SPACE,
        tcod.event.KeySym.PERIOD,
        # Escape (close menus)
        tcod.event.KeySym.ESCAPE,
        # Dialogue responses
        tcod.event.KeySym.Y,
        tcod.event.KeySym.N,
        # Random other keys that might do something
        tcod.event.KeySym.RETURN,
        tcod.event.KeySym.TAB,
        # Letters that might trigger hidden features
        tcod.event.KeySym.H,
        tcod.event.KeySym.M,
        tcod.event.KeySym.P,
        tcod.event.KeySym.G,
        tcod.event.KeySym.T,
        tcod.event.KeySym.R,
    ]

    # Modifiers to randomly apply
    MODIFIERS = [
        0,  # No modifier (80% chance)
        0,  # No modifier
        0,  # No modifier
        0,  # No modifier
        tcod.event.Modifier.SHIFT,  # Shift (10% chance)
        tcod.event.Modifier.CTRL,  # Ctrl (5% chance)
        tcod.event.Modifier.SHIFT | tcod.event.Modifier.CTRL,  # Shift+Ctrl (5% chance)
    ]

    def __init__(self, agent: GameTestAgent):
        self.agent = agent
        self.actions_taken = []
        self.key_presses = 0
        self.menu_toggles = 0
        self.exploits_used = 0

    def _simulate_keypress(self, key_sym: int, modifier: int = 0, hold_duration: int = 1):
        """
        Simulate a key press through the game's input handler.

        Args:
            key_sym: The tcod.event.KeySym to press
            modifier: Modifier flags (KMOD_SHIFT, KMOD_CTRL, etc.)
            hold_duration: How many times to repeat the key (simulating hold)

        Returns:
            True if game should continue, False if exited
        """
        for _ in range(hold_duration):
            # A real tcod KeyDown: the input handlers check isinstance(event, KeyDown),
            # so a stand-in object would be silently ignored
            event = tcod.event.KeyDown(
                scancode=tcod.event.KeySym(key_sym).scancode,
                sym=key_sym,
                mod=tcod.event.Modifier(modifier),
            )
            result = self.agent.engine.input_handler.handle_keydown(event)
            if not result:
                return False  # Game wants to exit

            # Game might be over
            if self.agent.engine.game_over:
                return False

        return True

    def run_chaos(self, max_actions: int = 200) -> dict:
        """
        Run chaotic keyboard fuzzing for N actions or until death/crash.

        Args:
            max_actions: Maximum number of key presses to attempt

        Returns:
            Statistics about the chaos session
        """
        stats = {
            "actions_taken": 0,
            "key_presses": 0,
            "unique_keys_pressed": set(),
            "modifiers_used": {
                "none": 0,
                "shift": 0,
                "ctrl": 0,
                "shift_ctrl": 0,
            },
            "crashed": False,
            "crash_reason": None,
            "final_state": None,
            "menus_toggled": 0,
        }

        try:
            for action in range(max_actions):
                if self.agent.engine.game_over:
                    break

                stats["actions_taken"] = action

                # Pick random key and modifier
                key_sym = random.choice(self.GAME_KEYS)
                modifier = random.choice(self.MODIFIERS)

                # Random hold duration (1-3 taps, weighted toward 1)
                hold_duration = random.choices([1, 2, 3], weights=[70, 20, 10])[0]

                # Track stats
                stats["unique_keys_pressed"].add(key_sym)
                stats["key_presses"] += hold_duration

                if modifier == 0:
                    stats["modifiers_used"]["none"] += 1
                elif modifier == tcod.event.Modifier.SHIFT:
                    stats["modifiers_used"]["shift"] += 1
                elif modifier == tcod.event.Modifier.CTRL:
                    stats["modifiers_used"]["ctrl"] += 1
                else:
                    stats["modifiers_used"]["shift_ctrl"] += 1

                # Track menu toggles (I, L, F, V, ESC)
                if key_sym in [
                    tcod.event.KeySym.I,
                    tcod.event.KeySym.L,
                    tcod.event.KeySym.F,
                    tcod.event.KeySym.V,
                    tcod.event.KeySym.ESCAPE,
                ]:
                    stats["menus_toggled"] += 1

                # Simulate the key press
                should_continue = self._simulate_keypress(key_sym, modifier, hold_duration)
                if not should_continue:
                    break

                # Record action
                self.actions_taken.append(
                    {
                        "action": action,
                        "key": key_sym,
                        "modifier": modifier,
                        "hold": hold_duration,
                        "player_pos": (self.agent.player.x, self.agent.player.y),
                        "player_hp": self.agent.player.cpu,
                    }
                )

        except Exception as e:
            stats["crashed"] = True
            stats["crash_reason"] = str(e)
            stats["crash_type"] = type(e).__name__
            # Re-raise so test framework catches it
            raise
        finally:
            stats["final_state"] = self.agent.get_state()
            # Convert set to count for JSON serialization
            stats["unique_keys_count"] = len(stats["unique_keys_pressed"])
            del stats["unique_keys_pressed"]  # Remove set (not JSON serializable)

        return stats


def _run(seed: int, actions: int):
    agent = GameTestAgent(seed=seed)
    start_pos = (agent.player.x, agent.player.y)
    start_turn = agent.engine.turn
    chaos = ChaosAgent(agent)
    stats = chaos.run_chaos(max_actions=actions)  # any crash is re-raised
    return agent, chaos, stats, start_pos, start_turn


class TestChaosAgent:
    """Tests using true chaos/keyboard fuzzing agents."""

    def test_random_keyspam_200_actions(self):
        """Random key spam for 200 actions plays real turns without crashing."""
        agent, chaos, stats, start_pos, start_turn = _run(seed=42, actions=200)

        # The keys must reach the game: turns pass and the player moves around
        assert agent.engine.turn > start_turn, "No key press advanced a turn"
        visited = {a["player_pos"] for a in chaos.actions_taken}
        assert len(visited) > 1, f"Player never moved from {start_pos}"
        print(
            f"\nChaos seed 42: {stats['actions_taken'] + 1} actions, turn {agent.engine.turn}, "
            f"{len(visited)} tiles, game_over={agent.engine.game_over}"
        )

    @pytest.mark.parametrize("seed", [1, 123, 456])
    def test_chaos_with_different_seeds(self, seed):
        """Chaos on other seeds (other maps) also plays real turns without crashing."""
        agent, chaos, stats, start_pos, start_turn = _run(seed=seed, actions=100)

        assert agent.engine.turn > start_turn, f"Seed {seed}: no key press advanced a turn"
        assert (agent.player.x, agent.player.y) != start_pos or len(
            {a["player_pos"] for a in chaos.actions_taken}
        ) > 1, f"Seed {seed}: player never moved"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])  # -s shows print output
