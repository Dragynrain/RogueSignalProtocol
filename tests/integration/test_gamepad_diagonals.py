"""
Phase 1.3: Diagonal Movement Precision Tests

Tests that 8-way direction detection is accurate for roguelike gameplay.
Diagonal aiming is critical for combat and exploration.

Test coverage:
- 8-way direction detection at boundary angles
- Equal angular zones (45° each)
- Diagonal moves consume exactly 1 turn
- All 8 diagonals work correctly
- Direction locking between tests
- 30ms settling period before direction lock

Note: Uses game_with_gamepad fixture from conftest.py
Uses mock_time fixture for reliable time control.
"""

import math

import pytest
import tcod.event
import tcod.sdl.joystick

from tests.conftest import get_movement_with_settling

# Shortcuts
CB = tcod.sdl.joystick.ControllerButton
CA = tcod.sdl.joystick.ControllerAxis


def angle_to_coords(angle_degrees, magnitude=32767):
    """Convert angle in degrees to (x, y) coordinates."""
    angle_rad = math.radians(angle_degrees)
    x = int(magnitude * math.cos(angle_rad))
    y = int(magnitude * math.sin(angle_rad))
    return x, y


class TestAllEightDirections:
    """Test that all 8 directions (4 cardinal + 4 diagonal) work correctly."""

    def test_all_four_cardinal_directions(self, game_with_gamepad, mock_time):
        """Test all 4 cardinal directions at 100% magnitude."""
        game, input_handler, controller = game_with_gamepad
        analog = input_handler.gamepad_handler.analog_handler

        test_cases = [
            (32767, 0, (1, 0)),  # East (0°)
            (0, 32767, (0, 1)),  # South (90°)
            (-32767, 0, (-1, 0)),  # West (180°)
            (0, -32767, (0, -1)),  # North (270°)
        ]

        for x, y, expected_movement in test_cases:
            # Reset stick and direction locking state
            analog.update_left_stick(x=0, y=0)
            analog.get_left_stick_movement_gameplay(game.turn)  # Process release

            # Get movement with settling period
            movement = get_movement_with_settling(analog, game, x, y, mock_time)
            assert movement == expected_movement, f"Cardinal direction ({x}, {y}) failed"

    def test_all_four_diagonal_directions(self, game_with_gamepad, mock_time):
        """Test all 4 diagonal directions at 100% magnitude."""
        game, input_handler, controller = game_with_gamepad
        analog = input_handler.gamepad_handler.analog_handler

        # For perfect 45° diagonals: x=y=23170 gives magnitude ≈ 32767
        diag = 23170

        test_cases = [
            (diag, -diag, (1, -1)),  # Northeast (315° in SDL coords)
            (diag, diag, (1, 1)),  # Southeast (45°)
            (-diag, diag, (-1, 1)),  # Southwest (135°)
            (-diag, -diag, (-1, -1)),  # Northwest (225°)
        ]

        for x, y, expected_movement in test_cases:
            # Reset stick and direction locking state
            analog.update_left_stick(x=0, y=0)
            analog.get_left_stick_movement_gameplay(game.turn)  # Process release

            # Get movement with settling period
            movement = get_movement_with_settling(analog, game, x, y, mock_time)
            assert movement == expected_movement, f"Diagonal direction ({x}, {y}) failed"


class TestBoundaryAngles:
    """Test direction detection at angle boundaries using equal 45° zones."""

    def test_angle_in_diagonal_zone(self, game_with_gamepad, mock_time):
        """Test at 316° - should map to northeast (NE zone is 292.5° to 337.5°)."""
        game, input_handler, controller = game_with_gamepad
        analog = input_handler.gamepad_handler.analog_handler

        # 316° should map to northeast (equal NE zone spans 292.5° to 337.5°)
        x, y = angle_to_coords(316)
        movement = get_movement_with_settling(analog, game, x, y, mock_time)
        assert movement == (1, -1), f"316° should map to northeast, got {movement}"

    def test_angle_at_diagonal_boundary(self, game_with_gamepad, mock_time):
        """Test at 340° - just past NE zone edge, should map to East (E zone starts at 337.5°)."""
        game, input_handler, controller = game_with_gamepad
        analog = input_handler.gamepad_handler.analog_handler

        # 340° is past the NE zone boundary (337.5°), so it's in East zone
        x, y = angle_to_coords(340)
        movement = get_movement_with_settling(analog, game, x, y, mock_time)
        # With equal 45° zones, 340° is East (not NE - that ends at 337.5°)
        assert movement == (1, 0), f"340° should map to east (past NE boundary), got {movement}"

        # The game turn hasn't changed yet - that happens when move_player is called
        # We're just testing that the analog handler returns a diagonal
        # Turn increment is handled by game logic, not input layer


class TestMagnitudeThreshold:
    """Test that magnitude below threshold returns no movement."""

    def test_below_threshold_returns_none(self, game_with_gamepad, mock_time):
        """Stick deflection below threshold should return None."""
        game, input_handler, controller = game_with_gamepad
        analog = input_handler.gamepad_handler.analog_handler

        # Small deflection (10% of max) - should be below threshold after deadzone
        analog.update_left_stick(x=3000, y=3000)

        # Even after waiting for settling, below-threshold should return None
        analog.get_left_stick_movement_gameplay(game.turn)  # Start settling
        mock_time.advance(0.035)  # Wait for settling period
        movement = analog.get_left_stick_movement_gameplay(game.turn)
        assert movement is None, "Small deflection should return None"

    def test_above_threshold_returns_direction(self, game_with_gamepad, mock_time):
        """Stick deflection above threshold should return direction."""
        game, input_handler, controller = game_with_gamepad
        analog = input_handler.gamepad_handler.analog_handler

        # Large deflection (100% of max) - definitely above threshold
        movement = get_movement_with_settling(analog, game, 32767, 0, mock_time)
        assert movement == (1, 0), "Large deflection should return direction"


# Direction for each 45 degree sector, starting at East and going clockwise
# (SDL y grows downward, so 90 degrees is South).
_SECTORS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]


@pytest.mark.parametrize("edge", [22.5 + 45 * k for k in range(8)])
def test_zone_edges_split_at_22_5_degrees(game_with_gamepad, mock_time, edge):
    """2 degrees either side of every sector edge lands in the neighbouring sectors."""
    game, input_handler, _ = game_with_gamepad
    analog = input_handler.gamepad_handler.analog_handler
    k = int((edge - 22.5) // 45)

    for angle, expected in ((edge - 2, _SECTORS[k]), (edge + 2, _SECTORS[(k + 1) % 8])):
        analog.update_left_stick(x=0, y=0)
        analog.get_left_stick_movement_gameplay(game.turn)  # release resets the lock
        x, y = angle_to_coords(angle)
        movement = get_movement_with_settling(analog, game, x, y, mock_time)
        assert movement == expected, f"{angle} degrees should map to {expected}, got {movement}"


def test_diagonal_stick_move_takes_one_turn(game_with_gamepad, mock_time):
    """A diagonal push through the real axis handler moves one tile diagonally in one turn."""
    game, input_handler, _ = game_with_gamepad
    px, py = game.player.x, game.player.y
    blocked = set(game.game_map.walls) | {(e.x, e.y) for e in game.enemies}
    free = [
        (dx, dy)
        for dx, dy in ((1, 1), (1, -1), (-1, 1), (-1, -1))
        if (px + dx, py + dy) not in blocked
    ]
    assert free, "test map should leave the player a free diagonal"
    dx, dy = free[0]

    def push():
        for axis, value in ((CA.LEFTX, 23170 * dx), (CA.LEFTY, 23170 * dy)):
            event = tcod.event.ControllerAxis(
                type="CONTROLLERAXISMOTION", which=0, axis=axis, value=value
            )
            input_handler.handle_controller_axis(event)

    turn = game.turn
    push()  # starts settling
    mock_time.advance(0.035)
    push()
    assert (game.player.x, game.player.y) == (px + dx, py + dy)
    assert game.turn == turn + 1
