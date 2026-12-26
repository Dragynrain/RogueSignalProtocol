"""
The status rows fit their space: the top bar keeps every resource, the
Ascension tag and the tutorial's concealment text however large the numbers
get, and the conditions row says how many conditions did not fit instead of
running off the screen.
"""

from unittest.mock import Mock, PropertyMock, patch

import pytest
import tcod

from rsp.core.config import GameConfig, GameSettings
from rsp.entities.base import Colors
from rsp.ui.status_bar import StatusBarRenderer


@pytest.fixture
def game():
    from rsp.core.engine import GameEngine

    engine = GameEngine(sound_manager=Mock(), settings=GameSettings())
    if engine.dialogue_state.is_active():
        engine.dialogue_state.close()
    return engine


def _console():
    return tcod.console.Console(GameConfig.SCREEN_WIDTH, GameConfig.SCREEN_HEIGHT)


def _row(console, y, x1=None):
    return "".join(chr(c) for c in console.ch[y, :x1])


def _top_bar(game):
    console = _console()
    StatusBarRenderer(settings=None).render_top_status_bar(console, game)
    return _row(console, 0, GameConfig.GAME_AREA_WIDTH())


class TestTopBar:
    def test_ascension_tag_survives_upgraded_heat(self, game):
        """A20 showed at 100 maximum heat and vanished at 120."""
        game.ascension_level = 20
        game.player.max_heat = 120
        assert "A20" in _top_bar(game)

    def test_everything_fits_at_the_largest_values(self, game):
        p = game.player
        game.ascension_level = 20
        p.max_cpu, p.cpu = 200, 200
        p.max_heat, p.heat = 200, 200
        p.trace_level = 100
        p.ram_total = 32
        with patch.object(type(p), "ram_used", new_callable=PropertyMock, return_value=32):
            bar = _top_bar(game)
        for text in ("CPU:200/200", "200/200", "Trace:100%", "RAM:32/32GB", "A20"):
            assert text in bar

    @pytest.mark.parametrize(
        "spotted,in_blind_spot,text",
        [(False, True, "CONCEALED"), (False, False, "EXPOSED"), (True, True, "TOO CLOSE!")],
    )
    def test_tutorial_concealment_text_shows_at_starting_values(
        self, game, spotted, in_blind_spot, text
    ):
        game.prologue_mode = True
        game.prologue_spotted_in_blind_spot = spotted
        p = game.player.position
        if in_blind_spot:
            game.game_map.blind_spots.add((p.x, p.y))
        else:
            game.game_map.blind_spots.discard((p.x, p.y))
        assert text in _top_bar(game)


class TestConditionsRow:
    def _row(self, game):
        console = _console()
        StatusBarRenderer(settings=None)._render_temporary_conditions(console, game)
        return _row(console, GameConfig.PANEL_Y() + 3)

    def test_many_conditions_stay_on_screen_and_say_what_is_missing(self, game):
        for key in game.player.temporary_effects:
            game.player.temporary_effects[key] = 12
        game.game_state.threat_scan_turns = 12
        game.player.speed_moves_remaining = 2
        row = self._row(game).rstrip()
        assert len(row) <= GameConfig.SCREEN_WIDTH - 1
        assert "more" in row

    def test_few_conditions_have_no_marker(self, game):
        game.player.temporary_effects["virus_turns"] = 3
        row = self._row(game)
        assert "Virus(3)" in row and "more" not in row

    def test_slowed_text_matches_the_slowed_halo(self, game):
        game.player.temporary_effects["movement_slowed_turns"] = 3
        console = _console()
        StatusBarRenderer(settings=None)._render_temporary_conditions(console, game)
        y = GameConfig.PANEL_Y() + 3
        x = _row(console, y).index("Slowed(")
        assert tuple(console.fg[y, x]) == Colors.SLOW

    def test_harmful_conditions_are_listed_first(self, game):
        for key in game.player.temporary_effects:
            game.player.temporary_effects[key] = 12
        row = self._row(game)
        assert row.index("Virus") < row.index("Invisible")
        assert row.index("Slowed") < row.index("Invisible")

    def test_names_match_the_map_legend(self, game):
        """Help's map page calls them invisible and slowed; so does the row."""
        game.player.temporary_effects["traffic_masquerade_turns"] = 4
        game.player.temporary_effects["movement_slowed_turns"] = 2
        row = self._row(game)
        assert "Slowed(2)" in row and "Invisible(4)" in row
        assert "Masquerade" not in row and "Movement" not in row


class TestWarningColoursFollowCapacity:
    """CPU 30%/60% and heat 60%/80% of the maximum: the same numbers as before
    at the starting 100, and in step with the bar after upgrades."""

    def test_defaults_unchanged(self):
        from rsp.utils.color_thresholds import ColorThresholdManager as T

        assert T.get_cpu_color(29, 100) == Colors.RED
        assert T.get_cpu_color(59, 100) == Colors.YELLOW
        assert T.get_cpu_color(60, 100) == Colors.GREEN
        assert T.get_heat_color(81, 100) == Colors.RED
        assert T.get_heat_color(61, 100) == Colors.YELLOW
        assert T.get_heat_color(60, 100) == Colors.GREEN

    def test_upgraded_capacity(self):
        from rsp.utils.color_thresholds import ColorThresholdManager as T

        assert T.get_cpu_color(70, 200) == Colors.YELLOW  # 35% full
        assert T.get_cpu_color(50, 200) == Colors.RED  # 25% full
        assert T.get_heat_color(130, 200) == Colors.YELLOW  # 65%
        assert T.get_heat_color(170, 200) == Colors.RED  # 85%

    def test_player_halo_uses_the_same_rule(self, game):
        from rsp.utils.color_thresholds import ColorThresholdManager as T

        p = game.player
        p.max_cpu, p.cpu = 200, 50
        assert T.is_player_critical(p)
        p.cpu = 70
        assert not T.is_player_critical(p)

    def test_status_bar_colours_cpu_by_share(self, game):
        p = game.player
        p.max_cpu, p.cpu = 200, 70
        console = _console()
        StatusBarRenderer(settings=None).render_top_status_bar(console, game)
        x = _row(console, 0).index("CPU")
        assert tuple(console.fg[0, x]) == Colors.YELLOW
