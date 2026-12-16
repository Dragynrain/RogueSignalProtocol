"""
Unit tests for overlay_rules.py: pure rules for graphics-mode overlays
(vision cones, alert halos, prediction arrows, trace vignette).
"""

from rsp.entities.base import EnemyState
from rsp.rendering.overlay_rules import halo_tint, merge_vision_cones, vision_rank

UNAWARE, ALERT, HOSTILE = (255, 255, 0), (255, 140, 0), (255, 0, 0)
STATE_COLORS = {"unaware": UNAWARE, "alert": ALERT, "hostile": HOSTILE, "disabled": (0, 0, 255)}


class TestVisionRank:
    def test_hostile_outranks_alert_outranks_unaware(self):
        assert (
            vision_rank(EnemyState.HOSTILE)
            > vision_rank(EnemyState.ALERT)
            > vision_rank(EnemyState.UNAWARE)
        )


class TestMergeVisionCones:
    def test_one_colour_per_tile_however_many_cones_cover_it(self):
        cones = [(0, UNAWARE, [(1, 1), (2, 1)]), (0, UNAWARE, [(2, 1), (3, 1)])]
        assert merge_vision_cones(cones) == {
            (1, 1): (0, UNAWARE),
            (2, 1): (0, UNAWARE),
            (3, 1): (0, UNAWARE),
        }

    def test_overlap_takes_the_most_urgent_state(self):
        cones = [(2, HOSTILE, [(5, 5)]), (0, UNAWARE, [(5, 5), (6, 5)]), (1, ALERT, [(5, 5)])]
        merged = merge_vision_cones(cones)
        assert merged[(5, 5)] == (2, HOSTILE)
        assert merged[(6, 5)] == (0, UNAWARE)

    def test_no_cones_no_tiles(self):
        assert merge_vision_cones([]) == {}


class TestHaloTint:
    def test_unaware_enemy_keeps_its_own_halo(self):
        assert halo_tint(EnemyState.UNAWARE, 0, STATE_COLORS) is None

    def test_alert_and_hostile_take_the_state_colour(self):
        assert halo_tint(EnemyState.ALERT, 0, STATE_COLORS) == ALERT
        assert halo_tint(EnemyState.HOSTILE, 0, STATE_COLORS) == HOSTILE

    def test_disabled_wins_over_state(self):
        assert halo_tint(EnemyState.HOSTILE, 2, STATE_COLORS) == (0, 0, 255)


class TestTraceVignette:
    CFG = {"start": 75, "max_alpha": 120, "pulse_hz": 0.8, "pulse_low": 0.6, "width": 0.4}

    def test_off_below_the_start(self):
        from rsp.rendering.overlay_rules import trace_vignette_alpha

        assert trace_vignette_alpha(74, 0.0, self.CFG) == 0

    def test_grows_with_trace_and_never_passes_the_max(self):
        from rsp.rendering.overlay_rules import trace_vignette_alpha

        mid = max(trace_vignette_alpha(87, t / 10, self.CFG) for t in range(30))
        full = max(trace_vignette_alpha(100, t / 10, self.CFG) for t in range(30))
        assert 0 < mid < full <= 120

    def test_pulses_between_low_and_full(self):
        from rsp.rendering.overlay_rules import trace_vignette_alpha

        values = [trace_vignette_alpha(100, t / 20, self.CFG) for t in range(40)]
        assert min(values) >= round(120 * 0.6) - 1 and max(values) <= 120
        assert max(values) - min(values) > 20


class TestVignetteBands:
    def test_bands_fade_inward(self):
        from rsp.rendering.overlay_rules import vignette_bands

        bands = vignette_bands((0, 0, 100, 80), alpha=100, width=4)
        assert [b[0] for b in bands] == [
            (0, 0, 100, 80),
            (1, 1, 98, 78),
            (2, 2, 96, 76),
            (3, 3, 94, 74),
        ]
        alphas = [b[1] for b in bands]
        assert alphas[0] == 100 and alphas == sorted(alphas, reverse=True) and alphas[-1] > 0

    def test_zero_alpha_draws_nothing(self):
        from rsp.rendering.overlay_rules import vignette_bands

        assert vignette_bands((0, 0, 100, 80), alpha=0, width=4) == []


class TestArrows:
    def test_arrow_rect_is_centred_and_scaled(self):
        from rsp.rendering.overlay_rules import arrow_rect

        assert arrow_rect((100, 200, 64, 64), 0.5) == (116, 216, 32, 32)

    def test_full_scale_is_the_tile(self):
        from rsp.rendering.overlay_rules import arrow_rect

        assert arrow_rect((0, 0, 48, 48), 1.0) == (0, 0, 48, 48)

    def test_arrow_fade_by_step(self):
        from rsp.rendering.overlay_rules import arrow_step

        fade = [1.0, 0.6, 0.35]
        assert [arrow_step(i, fade) for i in range(3)] == fade
        assert arrow_step(7, fade) == 0.35


class TestOverlayConfig:
    def test_overlay_settings_present(self):
        import json

        with open("graphics_tiles.json", encoding="utf-8") as f:
            ov = json.load(f)["overlays"]
        v, a = ov["trace_vignette"], ov["arrows"]
        assert 0 <= v["start"] < 100 and 0 < v["max_alpha"] <= 255 and 0 < v["width"] <= 1
        assert all(0 < s <= 1 for s in a["scale"]) and len(a["fade"]) == 3


class TestZoneEdges:
    def test_open_sides_are_the_neighbours_outside_the_zone(self):
        from rsp.rendering.overlay_rules import open_sides

        zone = {(1, 1), (2, 1)}
        # (above, below, left, right)
        assert open_sides((1, 1), lambda n: n not in zone) == (True, True, True, False)

    def test_strips_lie_inside_the_tile_on_the_open_sides_only(self):
        from rsp.rendering.overlay_rules import edge_strips

        assert edge_strips((10, 20, 64, 64), (True, False, False, True), 3) == [
            (10, 20, 64, 3),
            (71, 20, 3, 64),
        ]
        assert edge_strips((10, 20, 64, 64), (False, True, True, False), 3) == [
            (10, 81, 64, 3),
            (10, 20, 3, 64),
        ]
        assert edge_strips((0, 0, 64, 64), (False,) * 4, 3) == []
