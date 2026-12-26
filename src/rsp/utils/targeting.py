"""
What firing at the aiming cursor would do, from what the player knows, so the
cursor can show it before the exploit is fired:

- VALID: in range, and there is something for it to act on
- NO_EFFECT: firing would fail (out of range, no enemy the player can see on a
  single-target attack, not a free blind spot in sight for System Hop)
- DANGER: the blast would hit the player too

Only enemies the map shows count, so the cursor never reveals a hidden one.
No rendering here: graphics.py and glyphs.py colour the cursor from it.
"""

from rsp.core.data import GameData
from rsp.entities.base import Colors, Position, TargetingMode

VALID = "valid"
NO_EFFECT = "no_effect"
DANGER = "danger"

# Single-target exploits that fail without an enemy on the tile
NEEDS_ENEMY = {"code_injection", "buffer_overflow"}


def cursor_color(state: str) -> tuple[int, int, int]:
    """Aiming cursor colour, the same in both modes: white works, gray would
    fail, red would hit you too."""
    return {VALID: Colors.PURE_WHITE, NO_EFFECT: Colors.DARK_GRAY, DANGER: Colors.RED}[state]


def shown_enemy_at(game, position: Position):
    """The enemy at position, if the map shows it, else None."""
    from rsp.utils.inspection import EntityInspector

    enemy = game.enemy_manager.get_enemy_at_position(position)
    if enemy is not None and EntityInspector.enemy_is_shown(game, enemy):
        return enemy
    return None


def can_hop_to(game, origin: Position, target: Position) -> bool:
    """System Hop's rule (ExploitSystem._execute_system_hop), with only the
    enemies the player can see counting as occupying a tile."""
    game_map = game.game_map
    return (
        game_map.is_blind_spot(target)
        and game_map.is_valid_position(target)
        and game_map.has_line_of_sight_bresenham(origin, target)
        and shown_enemy_at(game, target) is None
    )


def cursor_state(game) -> str:
    """VALID, NO_EFFECT or DANGER for the exploit being aimed at the cursor."""
    exploit = GameData.EXPLOITS.get(game.targeting_exploit)
    if exploit is None:
        return VALID
    player, target = game.player.position, game.cursor_position
    if not target.is_valid(game.game_map.width, game.game_map.height):
        return NO_EFFECT
    distance = player.grid_distance_to(target)
    if distance > exploit.range:
        return NO_EFFECT
    if exploit.targeting == TargetingMode.AREA and exploit.damage > 0:
        return DANGER if distance <= exploit.effect_radius else VALID
    if game.targeting_exploit in NEEDS_ENEMY and shown_enemy_at(game, target) is None:
        return NO_EFFECT
    if game.targeting_exploit == "system_hop" and not can_hop_to(game, player, target):
        return NO_EFFECT
    return VALID
