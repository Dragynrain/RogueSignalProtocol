"""version.py must fail fast: game_rules.json is the only source of the version string."""

import json

import pytest

from rsp.core import version


def test_load_version_reads_game_rules(tmp_path, monkeypatch):
    (tmp_path / "game_rules.json").write_text(json.dumps({"version": "9.8.7"}), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert version._load_version() == "9.8.7"


def test_load_version_raises_when_game_rules_missing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(FileNotFoundError, match="game_rules.json"):
        version._load_version()


def test_load_version_raises_on_invalid_json(tmp_path, monkeypatch):
    (tmp_path / "game_rules.json").write_text("{not json", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(json.JSONDecodeError):
        version._load_version()


def test_load_version_raises_when_version_key_missing(tmp_path, monkeypatch):
    (tmp_path / "game_rules.json").write_text(json.dumps({"display": {}}), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(KeyError, match="version"):
        version._load_version()


def test_module_version_matches_game_rules():
    with open("game_rules.json", encoding="utf-8") as f:
        assert version.VERSION == json.load(f)["version"]
