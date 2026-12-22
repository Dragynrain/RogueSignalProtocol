"""
Test death handling consistency across all death types.

Every real damage source (combat, virus, overheat, self_damage) must:
1. Set game_over = True
2. Delete the save file on disk
3. Record the right death cause (and source) at the damage site
4. Set pending_death_dialogue = True
5. Finalize session metrics with that cause

Each case drives the real damage code, not check_death() directly, so a
damage site that forgets to call check_death() (and falls through to the
turn manager's "unknown" fallback) is caught.
"""

import pytest

from rsp.entities.base import EnemyState, Position
from rsp.entities.characters import Enemy
from rsp.systems.metrics import get_current_session, init_session_metrics
from rsp.systems.save import SaveGameManager
from tests.fixtures.real_game_data import create_real_enemy
from tests.test_agent import GameTestAgent


def _adjacent_enemy(engine, enemy):
    """Place an enemy on the tile east of the player and make it ready to act."""
    enemy.position = Position(engine.player.x + 1, engine.player.y)
    assert engine.game_map.is_valid_position(enemy.position), "Test needs a floor tile east of the player"
    enemy.state = EnemyState.HOSTILE
    enemy.last_seen_player = engine.player.position
    engine.enemies = [enemy]
    return enemy


def _combat(engine):
    bot = _adjacent_enemy(engine, create_real_enemy("bot", Position(0, 0)))
    engine.player.cpu = 1
    bot.attack_player(engine.player, game_engine=engine)
    return bot.type_data.name


def _virus(engine):
    engine.enemies = []
    engine.player.temporary_effects["virus_turns"] = 5
    engine.player.cpu = 1
    engine.game_session.process_turn()
    return None


def _overheat(engine):
    # Bump attack adds 8+ heat: 97 + 8 = 105, overheat damage 5 kills a 5 CPU player
    enemy = _adjacent_enemy(engine, Enemy(Position(0, 0), "scanner"))
    engine.player.heat = engine.player.max_heat - 3
    engine.player.cpu = 5
    engine._perform_bump_attack(enemy)
    return None


def _logic_bomb(engine):
    engine.enemies = []
    engine.player.cpu = 15
    engine.player.inventory_manager.equipped_exploits = ["logic_bomb"]
    engine.friendly_fire_confirmed = True
    engine.exploit_system.execute_exploit("logic_bomb", engine.player.position)
    return "Logic Bomb"


def _system_crash(engine):
    engine.enemies = []
    engine.player.cpu = 25
    engine.player.inventory_manager.equipped_exploits = ["system_crash"]
    engine.system_crash_confirmed = True
    engine.exploit_system.execute_exploit("system_crash", engine.player.position)
    return "System Crash"


DEATH_SOURCES = [
    pytest.param(_combat, "combat", id="combat"),
    pytest.param(_virus, "virus", id="virus"),
    pytest.param(_overheat, "overheat", id="overheat"),
    pytest.param(_logic_bomb, "self_damage", id="logic_bomb"),
    pytest.param(_system_crash, "self_damage", id="system_crash"),
]


class TestDeathHandlingConsistency:
    """Test that all death types are handled consistently."""

    @pytest.mark.parametrize("kill, expected_cause", DEATH_SOURCES)
    def test_real_death_deletes_save_and_records_cause(self, kill, expected_cause):
        """Each real damage source deletes the save file and records its cause."""
        agent = GameTestAgent(seed=42)
        engine = agent.engine
        engine.dialogue_state.close_and_clear_queue()
        init_session_metrics()

        assert SaveGameManager.save_game(engine)
        assert SaveGameManager.save_exists(), "Save should exist before death"

        expected_source = kill(engine)

        assert engine.player.cpu <= 0, "Setup should be lethal"
        assert engine.game_over is True
        assert engine.pending_death_dialogue is True
        assert not SaveGameManager.save_exists(), "Save file must be gone after death"
        event = engine.death_handler.death_event
        assert event is not None
        assert event.cause == expected_cause
        if expected_source is not None:
            assert event.source == expected_source

    def test_death_metrics_finalized(self):
        """Session metrics should be finalized with the death outcome."""
        agent = GameTestAgent(seed=42)
        session = init_session_metrics()
        session.turns_taken = 50

        agent.engine.player.temporary_effects["virus_turns"] = 5
        agent.engine.player.cpu = 1
        agent.engine.game_session.process_turn()

        assert get_current_session() is session
        assert session.victory is False
        assert session.death_cause == "virus"
        assert session.death_level == agent.engine.level
