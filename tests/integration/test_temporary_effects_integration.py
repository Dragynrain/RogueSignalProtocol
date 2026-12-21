"""
Temporary Effects Integration Tests

Tests the complete integration of temporary effect system:
- Buff/debuff chains and interactions
- Effect duration and expiration
- Stacking effects (same effect applied multiple times)
- Conflicting effects (buffs vs debuffs)
- Effect removal and cleanup
- Effects with combat system
- Effects with movement and stealth
- Edge cases and boundary conditions

These tests use REAL game objects with minimal mocking.
"""

import pytest

from rsp.entities.base import EnemyState, Position
from tests.fixtures.simple_fixtures import enemy_builder


def _tick(engine):
    """Decay effects through the same path the game loop uses."""
    engine.turn_processor._process_temporary_effects(engine.player)


class TestBasicEffectLifecycle:
    """Test basic temporary effect lifecycle."""

    def test_effect_expires_after_duration(self, basic_game_engine):
        """Test temporary effect expires after its duration."""

        # Apply effect with 3-turn duration
        basic_game_engine.player.temporary_effects["enhanced_vision_turns"] = 3

        # Verify effect active
        assert basic_game_engine.player.temporary_effects["enhanced_vision_turns"] == 3

        # Update effects (1 turn passes)
        _tick(basic_game_engine)
        assert basic_game_engine.player.temporary_effects["enhanced_vision_turns"] == 2

        # Update effects (2 turns passed)
        _tick(basic_game_engine)
        assert basic_game_engine.player.temporary_effects["enhanced_vision_turns"] == 1

        # Update effects (3 turns passed - effect should expire)
        _tick(basic_game_engine)
        assert (
            "enhanced_vision_turns" not in basic_game_engine.player.temporary_effects
            or basic_game_engine.player.temporary_effects["enhanced_vision_turns"] == 0
        )

    def test_multiple_effects_expire_independently(self, basic_game_engine):
        """Test multiple effects expire at different times."""

        # Apply multiple effects with different durations
        basic_game_engine.player.temporary_effects["enhanced_vision_turns"] = 5
        basic_game_engine.player.temporary_effects["traffic_masquerade_turns"] = 2
        basic_game_engine.player.temporary_effects["speed_boost_turns"] = 3

        # Process 2 turns
        _tick(basic_game_engine)
        _tick(basic_game_engine)

        # traffic_masquerade should expire
        assert basic_game_engine.player.temporary_effects.get("traffic_masquerade_turns", 0) == 0
        # Others should still be active
        assert basic_game_engine.player.temporary_effects.get("enhanced_vision_turns", 0) == 3
        assert basic_game_engine.player.temporary_effects.get("speed_boost_turns", 0) == 1


class TestEnhancedVisionEffects:
    """Test enhanced vision temporary effect."""

    def test_enhanced_vision_increases_range(self, basic_game_engine):
        """Test enhanced vision increases player vision range."""

        # Get normal vision range
        normal_range = basic_game_engine.player.get_vision_range()

        # Apply enhanced vision
        basic_game_engine.player.temporary_effects["enhanced_vision_turns"] = 5

        # Get enhanced range
        enhanced_range = basic_game_engine.player.get_vision_range()

        # Verify increase
        assert enhanced_range > normal_range, "Enhanced vision should increase range"

    def test_enhanced_vision_allows_wall_vision(self, basic_game_engine):
        """Test enhanced vision allows seeing through walls."""

        # Normal player cannot see through walls
        assert (
            not basic_game_engine.player.can_see_through_walls()
        ), "Normal player should not see through walls"

        # Apply enhanced vision
        basic_game_engine.player.temporary_effects["enhanced_vision_turns"] = 5

        # Verify wall vision
        assert (
            basic_game_engine.player.can_see_through_walls()
        ), "Enhanced vision should allow seeing through walls"

    def test_enhanced_vision_expires_and_range_resets(self, basic_game_engine):
        """Test vision range resets when enhanced vision expires."""

        # Apply and measure
        normal_range = basic_game_engine.player.get_vision_range()
        basic_game_engine.player.temporary_effects["enhanced_vision_turns"] = 1
        enhanced_range = basic_game_engine.player.get_vision_range()

        # Expire effect
        _tick(basic_game_engine)

        # Verify reset
        current_range = basic_game_engine.player.get_vision_range()
        assert current_range == normal_range, "Range should reset after effect expires"


class TestInvisibilityEffects:
    """Test invisibility (traffic_masquerade) temporary effect."""

    def test_invisibility_prevents_enemy_detection(self, basic_game_engine):
        """Test invisibility prevents normal enemy detection."""

        # Position player and enemy
        basic_game_engine.player.position = Position(20, 20)
        scanner = enemy_builder("scanner", pos=(21, 20))  # Adjacent
        basic_game_engine.enemies = [scanner]

        # Without invisibility - enemy can see
        can_see_visible = scanner.can_see_player(
            basic_game_engine.player, basic_game_engine.game_map
        )
        assert bool(can_see_visible), "Enemy should see visible player when adjacent"

        # Apply invisibility
        basic_game_engine.player.temporary_effects["traffic_masquerade_turns"] = 5

        # With invisibility - enemy cannot see
        can_see_invisible = scanner.can_see_player(
            basic_game_engine.player, basic_game_engine.game_map
        )
        assert not can_see_invisible, "Enemy should not see invisible player"

    def test_invisibility_expires_causes_detection(self, basic_game_engine):
        """Test player becomes visible when invisibility expires."""

        # Position player and enemy adjacent
        basic_game_engine.player.position = Position(20, 20)
        scanner = enemy_builder("scanner", pos=(21, 20))
        basic_game_engine.enemies = [scanner]

        # Apply invisibility with 1 turn remaining
        basic_game_engine.player.temporary_effects["traffic_masquerade_turns"] = 1
        can_see_invisible = scanner.can_see_player(
            basic_game_engine.player, basic_game_engine.game_map
        )
        assert not can_see_invisible, "Should not see invisible player"

        # Expire invisibility
        _tick(basic_game_engine)

        # Verify now visible
        can_see_visible = scanner.can_see_player(
            basic_game_engine.player, basic_game_engine.game_map
        )
        assert bool(can_see_visible), "Should see player after invisibility expires"

    def test_admin_sees_through_invisibility(self, basic_game_engine):
        """Test admin enemy can see invisible player."""

        # Position player and admin
        basic_game_engine.player.position = Position(20, 20)
        basic_game_engine.player.temporary_effects["traffic_masquerade_turns"] = 5
        admin = enemy_builder("admin", pos=(40, 40))
        basic_game_engine.enemies = [admin]

        # Admin should see invisible player
        can_see = admin.can_see_player(basic_game_engine.player, basic_game_engine.game_map)
        assert bool(can_see), "Admin should see invisible player"


class TestDisableEffects:
    """Test disable effects on enemies."""

    def test_disabled_enemy_cannot_see_player(self, basic_game_engine):
        """Test disabled enemy cannot see player."""

        # Position player and enemy adjacent
        basic_game_engine.player.position = Position(20, 20)
        scanner = enemy_builder("scanner", pos=(21, 20))
        scanner.disabled_turns = 3
        basic_game_engine.enemies = [scanner]

        # Disabled enemy should not see player
        can_see = scanner.can_see_player(basic_game_engine.player, basic_game_engine.game_map)
        assert not can_see, "Disabled enemy should not see player"


class TestEffectStacking:
    """Test stacking and interaction of multiple effects."""

    def test_multiple_different_effects_active_simultaneously(self, basic_game_engine):
        """Test multiple different effects can be active at once."""

        # Apply multiple effects
        basic_game_engine.player.temporary_effects["enhanced_vision_turns"] = 5
        basic_game_engine.player.temporary_effects["traffic_masquerade_turns"] = 3
        basic_game_engine.player.temporary_effects["speed_boost_turns"] = 4

        # Verify all active (check durations)
        assert (
            basic_game_engine.player.temporary_effects["enhanced_vision_turns"] > 0
        ), "Enhanced vision should be active"
        assert basic_game_engine.player.is_invisible(), "Invisibility should be active"

        # Process turn
        _tick(basic_game_engine)

        # All should still be active
        assert basic_game_engine.player.temporary_effects.get("enhanced_vision_turns", 0) == 4
        assert basic_game_engine.player.temporary_effects.get("traffic_masquerade_turns", 0) == 2
        assert basic_game_engine.player.temporary_effects.get("speed_boost_turns", 0) == 3

    def test_buff_and_debuff_coexist(self, basic_game_engine):
        """Test buff and debuff effects can exist simultaneously."""

        # Apply buff and debuff
        basic_game_engine.player.temporary_effects["enhanced_vision_turns"] = 3  # Buff
        basic_game_engine.player.temporary_effects["infection_turns"] = 3  # Debuff

        # Both should be active
        assert basic_game_engine.player.temporary_effects["enhanced_vision_turns"] == 3
        assert basic_game_engine.player.temporary_effects["infection_turns"] == 3

        # Update
        _tick(basic_game_engine)

        # Both should decrease
        assert basic_game_engine.player.temporary_effects.get("enhanced_vision_turns", 0) == 2
        assert basic_game_engine.player.temporary_effects.get("infection_turns", 0) == 2


class TestEffectEdgeCases:
    """Test edge cases with temporary effects."""

    def test_very_large_duration(self, basic_game_engine):
        """Test very large duration values work correctly."""

        # Apply effect with very large duration
        large_duration = 9999
        basic_game_engine.player.temporary_effects["enhanced_vision_turns"] = large_duration

        # Verify active (check duration)
        assert (
            basic_game_engine.player.temporary_effects["enhanced_vision_turns"] > 0
        ), "Effect should be active"

        # Process turns
        for _ in range(10):
            _tick(basic_game_engine)

        # Should still be active
        remaining = basic_game_engine.player.temporary_effects.get("enhanced_vision_turns", 0)
        assert remaining == large_duration - 10, "Duration should decrease correctly"

    def test_effect_removal_during_combat(self, basic_game_engine):
        """Test effect expiring during active combat."""

        # Position player and enemy for combat
        basic_game_engine.player.position = Position(20, 20)
        basic_game_engine.player.temporary_effects["enhanced_vision_turns"] = 1
        bot = enemy_builder("bot", pos=(21, 20))
        bot.state = EnemyState.HOSTILE
        basic_game_engine.enemies = [bot]

        # Verify effect active
        assert (
            basic_game_engine.player.temporary_effects["enhanced_vision_turns"] > 0
        ), "Effect should be active"

        # Process turn (effect expires during combat)
        basic_game_engine.process_turn()

        # Verify effect expired
        assert (
            basic_game_engine.player.temporary_effects.get("enhanced_vision_turns", 0) == 0
        ), "Effect should expire"

        # Verify game still stable
        assert (
            basic_game_engine.player.cpu > 0 or len(basic_game_engine.enemies) > 0
        ), "Game should remain stable"

    def test_multiple_effects_expire_same_turn(self, basic_game_engine):
        """Test multiple effects expiring on same turn."""

        # Apply multiple effects with same duration
        basic_game_engine.player.temporary_effects["enhanced_vision_turns"] = 1
        basic_game_engine.player.temporary_effects["traffic_masquerade_turns"] = 1
        basic_game_engine.player.temporary_effects["speed_boost_turns"] = 1

        # All active
        assert (
            basic_game_engine.player.temporary_effects["enhanced_vision_turns"] > 0
        ), "Should be active"
        assert basic_game_engine.player.is_invisible(), "Should be active"

        # Update effects (all expire)
        _tick(basic_game_engine)

        # All should expire
        assert (
            basic_game_engine.player.temporary_effects.get("enhanced_vision_turns", 0) == 0
        ), "Should expire"
        assert not basic_game_engine.player.is_invisible(), "Should expire"


class TestEffectWithGameplaySystems:
    """Test temporary effects integrated with other gameplay systems."""

    def test_invisibility_with_shadow_stealth(self, basic_game_engine):
        """Test invisibility combined with shadow stealth."""

        # Create shadow area
        shadow_pos = Position(20, 20)
        basic_game_engine.game_map.blind_spots.add((shadow_pos.x, shadow_pos.y))

        # Position player in shadow with invisibility
        basic_game_engine.player.position = shadow_pos
        basic_game_engine.player.temporary_effects["traffic_masquerade_turns"] = 5

        # Create enemy nearby
        scanner = enemy_builder("scanner", pos=(25, 20))
        basic_game_engine.enemies = [scanner]

        # Both stealth mechanisms should work
        assert basic_game_engine.game_map.is_blind_spot(shadow_pos), "Should be in shadow"
        assert basic_game_engine.player.is_invisible(), "Should be invisible"

        # Enemy should not see player
        can_see = scanner.can_see_player(basic_game_engine.player, basic_game_engine.game_map)
        assert not can_see, "Enemy should not see player with double stealth"

    def test_enhanced_vision_in_shadow(self, basic_game_engine):
        """Test enhanced vision while player is in shadow."""

        # Position player in shadow with enhanced vision
        shadow_pos = Position(20, 20)
        basic_game_engine.game_map.blind_spots.add((shadow_pos.x, shadow_pos.y))
        basic_game_engine.player.position = shadow_pos
        basic_game_engine.player.temporary_effects["enhanced_vision_turns"] = 5

        # Enhanced vision should work even in shadow
        assert (
            basic_game_engine.player.temporary_effects["enhanced_vision_turns"] > 0
        ), "Should have enhanced vision"
        assert basic_game_engine.game_map.is_blind_spot(shadow_pos), "Should be in shadow"

        # Player can see more while in shadow
        enhanced_range = basic_game_engine.player.get_vision_range()
        assert enhanced_range > 0, "Should have vision range"

    def test_effects_persist_across_turns(self, basic_game_engine):
        """Test effects persist correctly across multiple game turns."""

        # Apply long-duration effect
        basic_game_engine.player.temporary_effects["enhanced_vision_turns"] = 10

        # Process multiple game turns
        for turn in range(5):
            basic_game_engine.process_turn()

        # Effect should still be active
        remaining = basic_game_engine.player.temporary_effects.get("enhanced_vision_turns", 0)
        assert remaining == 5, "Effect should persist and decrease correctly"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
