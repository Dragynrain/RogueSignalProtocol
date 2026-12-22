# Test Agent Development Guide

How to build `GameTestAgent`-based agents (combat, exploration, stealth, and similar).

## The rule

Test primitives before building complexity. Do not add trace management until movement works, retreats until combat works, or strategy until the agent can clear one level.

## GameTestAgent API (`tests/test_agent.py`)

- `GameTestAgent(seed=None, level=1, ascension_level=0)` - headless `GameEngine(headless=True, load_save=False)`, intro dialogue dismissed
- Properties: `player`, `game_map`, `enemies`, `message_log`, `turn`, `engine`
- Actions: `move_player(dx, dy) -> bool` (True for moves and bump attacks), `step_toward(x, y) -> bool` (one pathfinding step, True if it moved or bump-attacked), `move_to(x, y, max_steps=100) -> bool` (True only if the player ends on (x, y)), `wait(turns=1)`
- Queries: `get_state()`, `get_enemy_at(x, y)`, `is_visible(x, y)`, `is_explored(x, y)`, `get_messages()`, `get_position_by_offset(dx, dy)`
- Setup and checks: `spawn_enemy(enemy_type, x, y)`, `clear_messages()`, `assert_no_errors()`, `assert_alive()`, `print_state()`

Enemy types come from `game_content.json` `enemies`: `scanner`, `patrol`, `bot`, `firewall`, `hunter`, `virus`, `inhibitor`, `admin`.

Helpers such as `count_adjacent_enemies()`, `find_nearest_enemy()`, `find_nearest_cpu_node()`, `find_choke_point()` are not on the base class. They live on `BarbarianAgent` in `tests/agents/test_barbarian_agent.py`; copy or subclass from there.

## Development checklist

1. **Movement.** `move_player(1, 0)` changes position on an open tile.
2. **Combat.** Spawn an enemy on a walkable adjacent tile, bump it, and check its `cpu` dropped or it left `agent.enemies`.

   ```python
   agent = YourAgent(seed=1)
   enemy = agent.spawn_enemy("bot", agent.player.x + 1, agent.player.y)
   start_cpu = enemy.cpu
   assert agent.move_player(1, 0)
   assert enemy not in agent.enemies or enemy.cpu < start_cpu
   ```

3. **Time tracking.** Count turns per activity (`BarbarianAgent` uses `combat_turns`, `turns_exploring`, `turns_charging`). If a combat agent spends little time adjacent to enemies, debug pathfinding before adding features.
4. **Clear one level.** A `clear_level()`-style method returns a dict with an explicit `status` (`BarbarianAgent.clear_level()` returns `status`, `turns`, `initial_enemies`, `kills`; status is `cleared`, `died`, `timeout`, or `timeout_gateway`). Assert on `status == "cleared"`, not on survival.
5. **Add features one at a time**, each with its own test (retreat on low HP, choke points, trace management, gateway transitions).

## Common mistakes

- **Duplicate condition checks.** Check retreat or victory conditions in one place (the caller), not in both the action function and the main loop.
- **Ignoring return values.** Use `moved = self.step_toward(x, y)` instead of re-computing movement from positions.
- **Asserting "survived".** `player.cpu > 0` is also true after a timeout. Assert on the returned status.

## Debug checklist

1. Time breakdown: where are the turns going?
2. Are all return values handled, including every status string?
3. Is the same check in more than one place?
4. Is a function returning early without progress (infinite loop)? Add turn counters and log the exit reason.
5. Is bump attack treated as success? `move_player()` returns True for attacks even though the position did not change.

## Minimal combat agent

```python
from tests.test_agent import GameTestAgent


class MinimalCombatAgent(GameTestAgent):
    def __init__(self, seed=None, max_turns=1000):
        super().__init__(seed=seed, level=1)
        self.max_turns = max_turns
        self.combat_turns = 0

    def nearest_enemy(self):
        if not self.enemies:
            return None
        px, py = self.player.x, self.player.y
        e = min(self.enemies, key=lambda e: max(abs(e.x - px), abs(e.y - py)))
        return e.x, e.y

    def run(self):
        for _ in range(self.max_turns):
            if self.player.cpu <= 0:
                return {"status": "died"}
            if not self.enemies:
                return {"status": "cleared"}
            target = self.nearest_enemy()
            if max(abs(target[0] - self.player.x), abs(target[1] - self.player.y)) == 1:
                self.combat_turns += 1
            self.step_toward(*target)
        return {"status": "timeout"}
```

## Where agents live

- Base class: `tests/test_agent.py`
- Agents: `tests/agents/` (barbarian, ninja, stealth/combat, item collector, exploit combo, ascension, prologue walkthrough, victory run)
- Older agent tests: `tests/integration/test_chaos_agent.py`, `test_drunk_agent.py`, `test_exploration_agent.py`, `test_gamepad_chaos_agent.py`, `test_scenario_agent.py`
- Running tests: `.claude/TESTING_GUIDE.md`
