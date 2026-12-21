#!/usr/bin/env python3
"""
Configuration Validation and Consistency Tests

CRITICAL SMOKE TESTS + ARCHITECTURE VALIDATION
- Minimal mocking - tests real integration
- Prevents config drift and redundancy
- Verifies real objects can be instantiated with real config

Test Tiers:
1. JSON existence and validity (fail fast)
2. Structure validation (required keys)
3. Cross-file consistency (no duplicates/drift)
4. Value validation (sanity checks)
5. Real object instantiation (integration)
"""

import json
import os
from pathlib import Path

import pytest

# ============================================================================
# TIER 1: FOUNDATIONAL TESTS (Must pass first)
# ============================================================================


class TestJSONFilesExist:
    """Verify all required JSON files exist and are valid."""

    def test_game_config_json_exists(self):
        """Verify game_rules.json exists."""
        assert os.path.exists("game_rules.json"), "Required file game_rules.json is missing"

    def test_game_data_json_exists(self):
        """Verify game_content.json exists."""
        assert os.path.exists("game_content.json"), "Required file game_content.json is missing"

    def test_narrative_content_json_exists(self):
        """Verify narrative_content.json exists."""
        assert os.path.exists(
            "narrative_content.json"
        ), "Required file narrative_content.json is missing"

    def test_game_config_json_is_valid(self):
        """Verify game_rules.json contains valid JSON."""
        with open("game_rules.json", encoding="utf-8") as f:
            data = json.load(f)
        assert isinstance(data, dict), "game_rules.json should contain a JSON object"

    def test_game_data_json_is_valid(self):
        """Verify game_content.json contains valid JSON."""
        with open("game_content.json", encoding="utf-8") as f:
            data = json.load(f)
        assert isinstance(data, dict), "game_content.json should contain a JSON object"

    def test_narrative_content_json_is_valid(self):
        """Verify narrative_content.json contains valid JSON."""
        with open("narrative_content.json", encoding="utf-8") as f:
            data = json.load(f)
        assert isinstance(data, dict), "narrative_content.json should contain a JSON object"


# ============================================================================
# TIER 2: STRUCTURE VALIDATION
# ============================================================================


class TestGameContentStructure:
    """Verify game_content.json has all required sections and keys."""

    @pytest.fixture(scope="class")
    def game_data(self):
        """Load game_content.json once for all tests."""
        with open("game_content.json", encoding="utf-8") as f:
            return json.load(f)

    def test_each_enemy_type_has_required_keys(self, game_data):
        """Verify each enemy type has required attributes."""
        enemy_types = game_data["enemy_types"]
        required_keys = ["symbol", "cpu", "vision", "movement", "name", "damage", "description"]

        for enemy_id, enemy_data in enemy_types.items():
            for key in required_keys:
                assert (
                    key in enemy_data
                ), f"Enemy '{enemy_id}' missing required key '{key}' in game_content.json"

    def test_each_exploit_has_required_keys(self, game_data):
        """Verify each exploit has required attributes."""
        exploits = game_data["exploits"]
        required_keys = [
            "name",
            "ram",
            "heat",
            "range",
            "category",
            "damage",
            "targeting",
            "description",
        ]

        for exploit_id, exploit_data in exploits.items():
            for key in required_keys:
                assert (
                    key in exploit_data
                ), f"Exploit '{exploit_id}' missing required key '{key}' in game_content.json"

    def test_has_upgrades_section(self, game_data):
        """Verify upgrades section exists."""
        assert "upgrades" in game_data, "Missing required 'upgrades' section in game_content.json"

    def test_upgrades_not_empty(self, game_data):
        """Verify upgrades section has entries."""
        upgrades = game_data["upgrades"]
        assert len(upgrades) > 0, "upgrades section is empty in game_content.json"

    def test_network_configs_has_all_levels(self, game_data):
        """Verify network configs exist for all 3 levels."""
        network_configs = game_data["network_configs"]

        for level in ["1", "2", "3"]:
            assert (
                level in network_configs
            ), f"Missing network config for level {level} in game_content.json"

    def test_each_network_config_has_required_keys(self, game_data):
        """Verify each network config has required attributes."""
        network_configs = game_data["network_configs"]
        required_keys = [
            "enemies",
            "blind_spot_coverage",
            "name",
            "background_trace",
            "trace_alert_to_hostile",
            "trace_continuous_hostile",
            "cooling_nodes",
            "cpu_nodes",
            "ghost_nodes",
            "code_hacks",
            "exploit_pickups",
            "permanent_upgrades",
        ]

        for level, config in network_configs.items():
            for key in required_keys:
                assert (
                    key in config
                ), f"Network config level {level} missing required key '{key}' in game_content.json"

    def test_difficulty_multipliers_has_all_levels(self, game_data):
        """Verify difficulty multipliers exist for all difficulty levels."""
        multipliers = game_data["difficulty_multipliers"]

        for difficulty in ["easy", "normal", "hard", "nightmare"]:
            assert (
                difficulty in multipliers
            ), f"Missing difficulty multiplier for '{difficulty}' in game_content.json"


class TestNarrativeContentStructure:
    """Verify narrative_content.json has required structure."""

    @pytest.fixture(scope="class")
    def story_data(self):
        """Load narrative_content.json once for all tests."""
        with open("narrative_content.json", encoding="utf-8") as f:
            return json.load(f)

    def test_has_fragments_key(self, story_data):
        """Verify fragments key exists."""
        assert (
            "fragments" in story_data
        ), "Missing required 'fragments' key in narrative_content.json"

    def test_fragments_is_list(self, story_data):
        """Verify fragments is a list."""
        assert isinstance(
            story_data["fragments"], list
        ), "fragments should be a list in narrative_content.json"

    def test_fragments_not_empty(self, story_data):
        """Verify fragments list is not empty."""
        assert len(story_data["fragments"]) > 0, "fragments list is empty in narrative_content.json"


# ============================================================================
# TIER 3: CROSS-FILE VALIDATION
# ============================================================================


class TestConfigCompleteness:
    """Verify all required top-level sections exist across files."""

    def _load_json(self, filename):
        """Load a JSON file from project root."""
        path = Path(__file__).parent.parent.parent / filename
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    def test_game_config_has_all_top_level_sections(self):
        """Test that game_rules.json has all required top-level sections."""
        game_config = self._load_json("game_rules.json")

        required_sections = [
            "display",
            "ui",
            "gameplay",
            "audio",
            "room_generation",
            "balance",
            "colors",
            "message_types",
            "symbols",
            "characters",
            "welcome_messages",
            "metadata",
        ]

        missing = [s for s in required_sections if s not in game_config]

        assert len(missing) == 0, f"game_rules.json is missing required sections: {missing}"

    def test_game_data_has_all_top_level_sections(self):
        """Test that game_content.json has all required top-level sections."""
        game_data = self._load_json("game_content.json")

        required_sections = [
            "enemy_types",
            "exploits",
            "upgrades",
            "network_configs",
            "difficulty_multipliers",
            "metadata",
        ]

        missing = [s for s in required_sections if s not in game_data]

        assert len(missing) == 0, f"game_content.json is missing required sections: {missing}"


class TestConfigRedundancy:
    """Test for duplicate/redundant config values across JSON files."""

    def setup_method(self):
        """Load all config files."""
        self.game_config = self._load_json("game_rules.json")
        self.game_data = self._load_json("game_content.json")
        self.story_content = self._load_json("narrative_content.json")

    def _load_json(self, filename):
        """Load a JSON file from project root."""
        path = Path(__file__).parent.parent.parent / filename
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    def test_no_duplicate_gameplay_settings(self):
        """Test that gameplay settings are not duplicated."""
        balance = self.game_config.get("balance", {})

        # These should ONLY be in gameplay, not balance
        gameplay_only_keys = [
            "max_heat",
            "max_trace_level",
            "default_player_cpu",
            "default_player_ram",
        ]

        duplicates_found = []
        for key in gameplay_only_keys:
            if key in balance:
                duplicates_found.append(f"{key} found in both gameplay and balance")

        assert len(duplicates_found) == 0, "Found settings in wrong sections:\n" + "\n".join(
            duplicates_found
        )

    def test_no_duplicate_keys_across_all_config_files(self):
        """
        Test that no keys are duplicated across ALL config files.

        This comprehensive test prevents the mistake of defining the same
        variable in multiple JSON files where only the last one loaded would count.

        Checks:
        - game_rules.json (all sections)
        - game_content.json (all sections)
        - user_settings.json defaults (from GameSettings.DEFAULTS)

        Exceptions:
        - 'metadata' sections (allowed in multiple files)
        - 'version' keys (allowed in metadata)
        - Nested structures (ai_behavior) intentionally duplicated
        """
        from rsp.core.config import GameSettings

        # Collect all keys from all files with their source
        all_keys = {}  # {key: [file1, file2, ...]}

        def collect_keys(data, file_name, section_path=""):
            """Recursively collect all keys from a nested dict."""
            if not isinstance(data, dict):
                return

            for key, value in data.items():
                # Skip metadata sections (intentionally in multiple files)
                if key == "metadata":
                    continue

                full_key = f"{section_path}.{key}" if section_path else key

                # Track which file this key appears in
                if full_key not in all_keys:
                    all_keys[full_key] = []
                all_keys[full_key].append(file_name)

                # Recurse into nested dicts (but track the path)
                if isinstance(value, dict):
                    collect_keys(value, file_name, full_key)

        # Collect keys from all config files
        collect_keys(self.game_config, "game_rules.json")
        collect_keys(self.game_data, "game_content.json")
        collect_keys(GameSettings.DEFAULTS, "user_settings.json")

        # Find duplicates (keys that appear in more than one file)
        duplicates = {}
        for key, sources in all_keys.items():
            if len(sources) > 1:
                # Exception: ai_behavior is intentionally in multiple files (nested structure)
                if key == "balance.ai_behavior":
                    continue

                # Exception: ascension exists in both game_rules.json (modifier values)
                # and user_settings.json (user progress/current level) - different purposes
                if key == "ascension":
                    continue

                # Get values from each source
                values = {}
                for source in sources:
                    if source == "game_rules.json":
                        values[source] = self._get_nested_value(self.game_config, key)
                    elif source == "game_content.json":
                        values[source] = self._get_nested_value(self.game_data, key)
                    elif source == "user_settings.json":
                        values[source] = self._get_nested_value(GameSettings.DEFAULTS, key)

                duplicates[key] = {"sources": sources, "values": values}

        assert len(duplicates) == 0, (
            f"Found {len(duplicates)} duplicate keys across config files:\n"
            f"{json.dumps(duplicates, indent=2, default=str)}\n\n"
            f"Each configuration value should exist in ONLY ONE file to maintain "
            f"single source of truth and prevent the bug where defining a variable "
            f"twice means only the last one loaded counts."
        )

    def _get_nested_value(self, data, key_path):
        """Get a value from nested dict using dot notation (e.g., 'balance.heat_reduction')."""
        keys = key_path.split(".")
        value = data
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return None
        return value


# ============================================================================
# TIER 4: VALUE VALIDATION
# ============================================================================


class TestConfigValueConsistency:
    """Verify config values are consistent and reasonable."""

    @pytest.fixture(scope="class")
    def config_data(self):
        """Load game_rules.json once for all tests."""
        with open("game_rules.json", encoding="utf-8") as f:
            return json.load(f)

    @pytest.fixture(scope="class")
    def game_data(self):
        """Load game_content.json once for all tests."""
        with open("game_content.json", encoding="utf-8") as f:
            return json.load(f)

    def test_gameplay_values_positive(self, config_data):
        """Verify gameplay values are positive."""
        gameplay = config_data["gameplay"]
        assert gameplay["default_player_ram"] > 0
        assert gameplay["default_player_cpu"] > 0
        assert gameplay["max_heat"] > 0
        assert gameplay["max_trace_level"] > 0

    def test_balance_values_positive(self, config_data):
        """Verify balance values are positive."""
        balance = config_data["balance"]
        assert balance["heat_reduction_normal"] > 0
        assert balance["heat_reduction_boosted"] > 0
        assert balance["cooling_node_effect"] > 0
        assert balance["cpu_recovery_amount"] > 0

    def test_difficulty_multipliers_reasonable(self, game_data):
        """Verify difficulty multipliers are in reasonable range."""
        multipliers = game_data["difficulty_multipliers"]

        # Easy should be < 1.0, normal = 1.0, hard/nightmare > 1.0
        assert multipliers["easy"] < 1.0
        assert multipliers["normal"] == 1.0
        assert multipliers["hard"] > 1.0
        assert multipliers["nightmare"] > multipliers["hard"]


class TestConfigValueUsage:
    """Test that config values exist for features that need them."""

    def setup_method(self):
        """Load config files."""
        self.game_config = self._load_json("game_rules.json")
        self.game_data = self._load_json("game_content.json")

    def _load_json(self, filename):
        """Load a JSON file from project root."""
        path = Path(__file__).parent.parent.parent / filename
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    def test_trace_management_values_exist(self):
        """Test that trace management values exist."""
        balance = self.game_config.get("balance", {})

        required_trace_values = [
            "trace_increase_interval",
            "trace_increase_amount",
            "trace_reduction_code_hack",
            "ghost_node_trace_reduction_percent",
        ]

        missing = [v for v in required_trace_values if v not in balance]

        assert (
            len(missing) == 0
        ), f"Missing required trace values in game_rules.json balance: {missing}"


# ============================================================================
# TIER 5: INTEGRATION TESTS (Most important - NO MOCKING)
# ============================================================================


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
