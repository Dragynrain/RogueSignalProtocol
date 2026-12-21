#!/usr/bin/env python3
"""
Fail-fast config loading.

Per CLAUDE.md: "Fail-fast on missing game_content.json, game_rules.json,
narrative_content.json, default_bindings.json. ONLY user_settings.json defaults.
No hardcoded fallbacks."

Each test runs in a temp directory holding copies of the real config files, with one
file removed, corrupted, or missing a required key, and checks the loader raises.
(default_bindings.json is covered by tests/unit/test_input_mappings_json.py.)
"""

import json
import os
import shutil
from pathlib import Path

import pytest

from rsp.core.config import GameBalance, GameConfig
from rsp.core.data_loading import DataLoader

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_FILES = ["game_rules.json", "game_content.json", "narrative_content.json"]


@pytest.fixture
def config_dir(tmp_path, monkeypatch):
    """Temp working directory with copies of the real config files. Restores loader state."""
    for name in CONFIG_FILES:
        shutil.copy(PROJECT_ROOT / name, tmp_path / name)
    monkeypatch.setattr(DataLoader, "_game_data", None)
    monkeypatch.setattr(DataLoader, "_story_fragments", None)
    monkeypatch.setattr(DataLoader, "_config", None)
    old_cwd = os.getcwd()
    os.chdir(tmp_path)
    try:
        yield tmp_path
    finally:
        os.chdir(old_cwd)
        # Reload the real config so later tests see untouched class attributes
        GameConfig._config_data = None
        GameConfig.load_from_json()
        GameBalance.load_from_json()


def _drop_key(path: Path, dotted_key: str) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    node = data
    *parents, last = dotted_key.split(".")
    for part in parents:
        node = node[part]
    del node[last]
    path.write_text(json.dumps(data), encoding="utf-8")


class TestGameRulesFailFast:
    def test_missing_game_rules_raises(self, config_dir):
        (config_dir / "game_rules.json").unlink()
        with pytest.raises(FileNotFoundError, match="game_rules.json"):
            GameConfig.load_from_json()

    def test_invalid_game_rules_json_raises(self, config_dir):
        (config_dir / "game_rules.json").write_text("{broken", encoding="utf-8")
        with pytest.raises(json.JSONDecodeError):
            GameConfig.load_from_json()

    def test_missing_required_key_raises_naming_key(self, config_dir):
        _drop_key(config_dir / "game_rules.json", "display.map_width")
        with pytest.raises(KeyError, match="map_width"):
            GameConfig.load_from_json()

    def test_missing_balance_key_raises(self, config_dir):
        _drop_key(config_dir / "game_rules.json", "balance.heat_reduction_normal")
        GameConfig._config_data = None
        with pytest.raises(KeyError, match="heat_reduction_normal"):
            GameConfig.load_from_json()
            GameBalance.load_from_json()

    def test_data_loader_config_missing_raises(self, config_dir):
        (config_dir / "game_rules.json").unlink()
        with pytest.raises(FileNotFoundError, match="game_rules.json"):
            DataLoader.load_config()

    def test_data_loader_config_invalid_raises(self, config_dir):
        (config_dir / "game_rules.json").write_text("{broken", encoding="utf-8")
        with pytest.raises(json.JSONDecodeError):
            DataLoader.load_config()


class TestGameContentFailFast:
    def test_missing_game_content_raises(self, config_dir):
        (config_dir / "game_content.json").unlink()
        with pytest.raises(FileNotFoundError, match="game_content.json"):
            DataLoader.load_game_data()

    def test_invalid_game_content_raises(self, config_dir):
        (config_dir / "game_content.json").write_text("[1, 2", encoding="utf-8")
        with pytest.raises(json.JSONDecodeError):
            DataLoader.load_game_data()

    def test_missing_section_raises(self):
        with pytest.raises(KeyError, match="enemy_types"):
            DataLoader._get_section("enemy_types", {"exploits": {}})

    def test_unknown_difficulty_raises(self):
        with pytest.raises(KeyError, match="no_such_difficulty"):
            GameBalance.get_enemy_difficulty_multiplier("no_such_difficulty")


class TestNarrativeContentFailFast:
    def test_missing_narrative_content_raises(self, config_dir):
        (config_dir / "narrative_content.json").unlink()
        with pytest.raises(FileNotFoundError, match="narrative_content.json"):
            DataLoader.load_story_fragments()

    def test_missing_fragments_key_raises(self, config_dir):
        _drop_key(config_dir / "narrative_content.json", "fragments")
        with pytest.raises(KeyError, match="fragments"):
            DataLoader.load_story_fragments()


class TestRealConfigLoads:
    """One explicit check that the shipped config loads, with a clear failure message."""

    def test_shipped_config_loads(self):
        GameConfig._config_data = None
        GameConfig.load_from_json()
        GameBalance.load_from_json()
        assert DataLoader.load_game_data()["enemy_types"]
        assert DataLoader.load_story_fragments()
