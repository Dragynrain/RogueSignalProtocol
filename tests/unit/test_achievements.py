"""
Unit tests for achievement system (game_achievements.py).

Tests achievement checking logic, unlocking conditions, and manager functionality.
"""

from collections import Counter

import pytest

from rsp.systems.achievements import (
    ALL_ACHIEVEMENTS,
    AchievementChecker,
    AchievementManager,
)
from rsp.systems.metrics import LifetimeMetrics, SessionMetrics

# Note: clean_achievement_state fixture is now available from conftest.py


@pytest.fixture
def sample_session():
    """Create a sample session metrics object."""
    return SessionMetrics(
        session_id="test_session",
        timestamp_start=1000.0,
        victory=False,
        death_cause=None,
        death_level=0,
    )


@pytest.fixture
def sample_lifetime():
    """Create a sample lifetime metrics object."""
    return LifetimeMetrics()


# ============================================================================
# Combat Achievements
# ============================================================================


# ============================================================================
# Stealth Achievements
# ============================================================================


def test_ghost_protocol_achievement(clean_achievement_state, sample_session):
    """Test ghost_protocol achievement (level complete, never detected)."""
    sample_session.levels_completed = 1
    sample_session.ever_detected = False

    unlocked = AchievementChecker.check_session_achievements(sample_session, set())
    assert "ghost_protocol" in unlocked


def test_ghost_protocol_not_unlocked_if_detected(clean_achievement_state, sample_session):
    """Test ghost_protocol doesn't unlock if player was detected."""
    sample_session.levels_completed = 1
    sample_session.ever_detected = True

    unlocked = AchievementChecker.check_session_achievements(sample_session, set())
    assert "ghost_protocol" not in unlocked


def test_shadow_master_achievement(clean_achievement_state, sample_session):
    """Test blind_spot_master achievement with 5+ shadow kills."""
    sample_session.ambushes_from_blind_spots = 7

    unlocked = AchievementChecker.check_session_achievements(sample_session, set())
    assert "blind_spot_master" in unlocked


def test_invisible_victory_achievement(clean_achievement_state, sample_session):
    """Test invisible_victory achievement (win without detection)."""
    sample_session.victory = True
    sample_session.ever_detected = False

    unlocked = AchievementChecker.check_session_achievements(sample_session, set())
    assert "invisible_victory" in unlocked


# ============================================================================
# Efficiency & Speed Achievements
# ============================================================================


def test_speedrunner_not_unlocked_defeat(clean_achievement_state, sample_session):
    """Test speedrunner doesn't unlock on defeat."""
    sample_session.victory = False
    sample_session.turns_taken = 85

    unlocked = AchievementChecker.check_session_achievements(sample_session, set())
    assert "speedrunner" not in unlocked


def test_resource_efficient_achievement(clean_achievement_state, sample_session):
    """Test resource_efficient achievement (win without code hacks)."""
    sample_session.victory = True
    sample_session.used_any_code_hacks = False

    unlocked = AchievementChecker.check_session_achievements(sample_session, set())
    assert "resource_efficient" in unlocked


def test_pure_skill_achievement(clean_achievement_state, sample_session):
    """Test pure_skill achievement (win without exploits or code hacks)."""
    sample_session.victory = True
    sample_session.used_any_exploits = False
    sample_session.used_any_code_hacks = False

    unlocked = AchievementChecker.check_session_achievements(sample_session, set())
    assert "pure_skill" in unlocked


# ============================================================================
# Challenge Achievements
# ============================================================================


def test_untouchable_achievement(clean_achievement_state, sample_session):
    """Test untouchable achievement (win without damage)."""
    sample_session.victory = True
    sample_session.took_any_damage = False

    unlocked = AchievementChecker.check_session_achievements(sample_session, set())
    assert "untouchable" in unlocked


def test_no_trace_achievement(clean_achievement_state, sample_session):
    """Test no_trace achievement (win with low trace)."""
    sample_session.victory = True
    sample_session.trace_increases = 2  # Very few trace increases

    unlocked = AchievementChecker.check_session_achievements(sample_session, set())
    assert "no_trace" in unlocked


def test_minimalist_achievement(clean_achievement_state, sample_session):
    """Test minimalist achievement (win with ≤3 exploits)."""
    sample_session.victory = True
    sample_session.exploits_equipped = Counter(
        {"system_hop": 1, "code_injection": 1, "buffer_overflow": 1}
    )

    unlocked = AchievementChecker.check_session_achievements(sample_session, set())
    assert "minimalist" in unlocked


def test_pacifist_achievement(clean_achievement_state, sample_session):
    """Test pacifist achievement (complete level with ≤5 kills on that level)."""
    sample_session.levels_completed = 1
    # min_kills_any_level tracks the minimum kills on any single completed level
    sample_session.min_kills_any_level = 5

    unlocked = AchievementChecker.check_session_achievements(sample_session, set())
    assert "pacifist" in unlocked


def test_pacifist_not_unlocked_with_6_kills_on_level(clean_achievement_state, sample_session):
    """Test pacifist NOT unlocked if minimum kills on any level > 5."""
    sample_session.levels_completed = 1
    sample_session.min_kills_any_level = 6

    unlocked = AchievementChecker.check_session_achievements(sample_session, set())
    assert "pacifist" not in unlocked


def test_pacifist_unlocked_if_any_level_had_low_kills(clean_achievement_state, sample_session):
    """Test pacifist unlocked if ANY completed level had <= 5 kills, even if others had more."""
    sample_session.levels_completed = 3
    # Player completed 3 levels: level 1 with 10 kills, level 2 with 3 kills, level 3 with 8 kills
    # min_kills_any_level = 3 (from level 2)
    sample_session.min_kills_any_level = 3

    unlocked = AchievementChecker.check_session_achievements(sample_session, set())
    assert "pacifist" in unlocked


# ============================================================================
# Mastery Achievements
# ============================================================================


# ============================================================================
# Lifetime Achievements
# ============================================================================


# ============================================================================
# AchievementManager Tests
# ============================================================================


def test_achievement_manager_load_achievements(clean_achievement_state):
    """Test loading unlocked achievements."""
    unlocked_list = ["first_blood", "speedrunner", "ghost_protocol"]
    AchievementManager.load_unlocked_achievements(unlocked_list)

    assert AchievementManager.is_unlocked("first_blood")
    assert AchievementManager.is_unlocked("speedrunner")
    assert AchievementManager.is_unlocked("ghost_protocol")
    assert not AchievementManager.is_unlocked("massacre")


def test_achievement_manager_check_and_queue(clean_achievement_state, sample_session):
    """Test checking achievements and queueing popups."""
    sample_session.enemies_killed["virus"] = 1
    sample_session.victory = True
    sample_session.turns_taken = 95

    newly_unlocked = AchievementManager.check_achievements(sample_session)

    assert "first_blood" in newly_unlocked
    assert "speedrunner" in newly_unlocked
    assert AchievementManager.has_pending_popups()


def test_achievement_manager_popup_queue(clean_achievement_state):
    """Test popup queue management."""
    AchievementManager._pending_popups = ["first_blood", "speedrunner", "massacre"]

    assert AchievementManager.has_pending_popups()

    popup1 = AchievementManager.get_next_popup()
    assert popup1 == "first_blood"
    assert AchievementManager.has_pending_popups()

    popup2 = AchievementManager.get_next_popup()
    assert popup2 == "speedrunner"

    popup3 = AchievementManager.get_next_popup()
    assert popup3 == "massacre"

    assert not AchievementManager.has_pending_popups()
    assert AchievementManager.get_next_popup() is None


def test_achievement_manager_no_duplicate_unlocks(clean_achievement_state, sample_session):
    """Test that already-unlocked achievements aren't re-unlocked."""
    sample_session.enemies_killed["virus"] = 1

    # First unlock
    AchievementManager.check_achievements(sample_session)
    assert AchievementManager.is_unlocked("first_blood")

    # Clear pending popups
    AchievementManager.clear_pending_popups()

    # Try to unlock again
    newly_unlocked = AchievementManager.check_achievements(sample_session)
    assert "first_blood" not in newly_unlocked
    assert not AchievementManager.has_pending_popups()


def test_achievement_manager_get_unlock_progress(clean_achievement_state):
    """Test getting unlock progress statistics."""
    AchievementManager.load_unlocked_achievements(["first_blood", "speedrunner"])

    unlocked, total = AchievementManager.get_unlock_progress()
    assert unlocked == 2
    assert total == len(ALL_ACHIEVEMENTS)


def test_achievement_manager_get_by_category(clean_achievement_state):
    """Test getting achievements by category."""
    combat_achievements = AchievementManager.get_achievements_by_category("combat")
    assert (
        len(combat_achievements) == 7
    )  # first_blood, massacre, overkill, crowd_control, efficient_killer, admin_slayer, full_clear

    stealth_achievements = AchievementManager.get_achievements_by_category("stealth")
    assert (
        len(stealth_achievements) == 5
    )  # silent_assassin, ghost_protocol, blind_spot_master, invisible_victory, shadow_dancer


# ============================================================================
# Edge Cases
# ============================================================================


def test_multiple_achievements_one_session(clean_achievement_state, sample_session):
    """Test unlocking multiple achievements in a single session."""
    # Set up for multiple achievements
    sample_session.victory = True
    sample_session.turns_taken = 95  # speedrunner
    sample_session.enemies_killed["virus"] = 25  # first_blood, massacre
    sample_session.max_single_hit_damage = 120  # overkill
    sample_session.highest_heat_reached = 45  # heat_master
    sample_session.took_any_damage = False  # untouchable
    sample_session.ever_detected = False  # invisible_victory

    unlocked = AchievementChecker.check_session_achievements(sample_session, set())

    assert "first_blood" in unlocked
    assert "massacre" in unlocked
    assert "overkill" in unlocked
    assert "speedrunner" in unlocked
    assert "heat_master" in unlocked
    assert "untouchable" in unlocked
    assert "invisible_victory" in unlocked


def test_achievement_info_retrieval(clean_achievement_state):
    """Test retrieving achievement information."""
    first_blood = AchievementManager.get_achievement_info("first_blood")

    assert first_blood is not None
    assert first_blood.name == "First Blood"
    assert first_blood.icon == "[BLOOD]"
    assert first_blood.category == "combat"


# ============================================================================
# Threshold boundaries: each numeric achievement must NOT unlock one step short of
# its threshold and MUST unlock exactly at it. Thresholds are written out here on
# purpose (not read from the module constants) so lowering a constant fails a test.
# ============================================================================


def _set_kills(s, n):
    s.enemies_killed = Counter({"bot": n})


def _set_unique(attr):
    def setter(s, n):
        setattr(s, attr, {f"item_{i}" for i in range(n)})

    return setter


def _set_attr(attr):
    def setter(s, n):
        setattr(s, attr, n)

    return setter


def _set_aoe(s, n):
    s.aoe_multi_kills = Counter({n: 1})


def _set_efficient_turns(s, n):
    # 2 kills per turn keeps the average above 1.5, so only the turn count matters
    s.turns_with_kills = n
    s.enemies_killed = Counter({"bot": 2 * n})


def _victory_with(attr):
    def setter(s, n):
        s.victory = True
        setattr(s, attr, n)

    return setter


# (achievement_id, setter, value that unlocks, value one step short)
SESSION_AT_LEAST = [
    ("first_blood", _set_kills, 1, 0),
    ("kill_streak_5", _set_kills, 5, 4),
    ("kill_streak_10", _set_kills, 10, 9),
    ("massacre", _set_kills, 20, 19),
    ("overkill", _set_attr("max_single_hit_damage"), 50, 49),
    ("crowd_control", _set_aoe, 5, 4),
    ("efficient_killer", _set_efficient_turns, 5, 4),
    ("silent_assassin", _set_attr("max_stealth_streak"), 10, 9),
    ("blind_spot_master", _set_attr("ambushes_from_blind_spots"), 5, 4),
    ("heat_spike", _set_attr("highest_heat_reached"), 50, 49),
    ("master_hacker", _set_unique("unique_exploits_used_this_run"), 10, 9),
    ("code_collector", _set_unique("unique_code_hacks_used_this_run"), 6, 5),
    ("enemy_database", _set_unique("unique_enemies_encountered"), 5, 4),
    ("explorer", _set_unique("special_nodes_discovered"), 3, 2),
    ("survivor", _set_attr("turns_taken"), 500, 499),
    ("shadow_dancer", _set_attr("turns_in_blind_spots"), 100, 99),
    ("sensor_sweep", _victory_with("ascension_level"), 5, 4),
    ("firewall_breaker", _victory_with("ascension_level"), 10, 9),
    ("silent_running", _victory_with("ascension_level"), 15, 14),
    ("ascension_master", _victory_with("ascension_level"), 20, 19),
]

# Achievements that require staying UNDER a limit on a victory: (id, setter, unlocks, fails)
SESSION_AT_MOST = [
    ("speedrunner", _victory_with("turns_taken"), 99, 100),
    ("heat_master", _victory_with("highest_heat_reached"), 49, 50),
    ("cold_blooded", _victory_with("highest_heat_reached"), 25, 26),
    ("close_call", _victory_with("final_cpu"), 5, 6),
    ("no_trace", _victory_with("highest_trace_reached"), 49, 50),
]

LIFETIME_AT_LEAST = [
    ("rookie", "total_games", 3, 2),
    ("veteran", "total_games", 10, 9),
    ("persistent", "total_victories", 5, 4),
    ("legendary", "total_victories", 20, 19),
]


def _new_session():
    return SessionMetrics(session_id="boundary", timestamp_start=1000.0)


@pytest.mark.parametrize(
    "achievement_id,setter,unlock_value,short_value",
    SESSION_AT_LEAST + SESSION_AT_MOST,
    ids=[c[0] for c in SESSION_AT_LEAST + SESSION_AT_MOST],
)
def test_session_achievement_threshold_boundary(
    clean_achievement_state, achievement_id, setter, unlock_value, short_value
):
    unlocked_session = _new_session()
    setter(unlocked_session, unlock_value)
    assert achievement_id in AchievementChecker.check_session_achievements(unlocked_session, set())

    short_session = _new_session()
    setter(short_session, short_value)
    assert achievement_id not in AchievementChecker.check_session_achievements(short_session, set())


@pytest.mark.parametrize(
    "achievement_id,attr,unlock_value,short_value",
    LIFETIME_AT_LEAST,
    ids=[c[0] for c in LIFETIME_AT_LEAST],
)
def test_lifetime_achievement_threshold_boundary(
    clean_achievement_state, achievement_id, attr, unlock_value, short_value
):
    at = LifetimeMetrics()
    setattr(at, attr, unlock_value)
    assert achievement_id in AchievementChecker.check_lifetime_achievements(at, set())

    short = LifetimeMetrics()
    setattr(short, attr, short_value)
    assert achievement_id not in AchievementChecker.check_lifetime_achievements(short, set())


def test_efficient_killer_average_boundary(clean_achievement_state):
    """1.5 kills per turn unlocks, just under does not (10 turns: 15 vs 14 kills)."""
    at = _new_session()
    at.turns_with_kills = 10
    at.enemies_killed = Counter({"bot": 15})
    assert "efficient_killer" in AchievementChecker.check_session_achievements(at, set())

    short = _new_session()
    short.turns_with_kills = 10
    short.enemies_killed = Counter({"bot": 14})
    assert "efficient_killer" not in AchievementChecker.check_session_achievements(short, set())


def test_master_hacker_description_names_the_real_count():
    from rsp.systems.achievements import EXPLOITS_PER_RUN, MASTERY_ACHIEVEMENTS

    description = MASTERY_ACHIEVEMENTS["master_hacker"].description
    assert str(EXPLOITS_PER_RUN) in description
    assert "all" not in description.lower()
