#!/usr/bin/env python3
"""
Test Category 4: Game State Persistence Tests
Comprehensive tests for save/load system data integrity and error handling.
"""

import json
from unittest.mock import patch

from rsp.systems.save import SaveGameManager


class TestCorruptionRecovery:
    """Test corruption recovery and error handling."""

    def test_permission_error_handling(self, tmp_path, monkeypatch):
        """An existing but unreadable save file returns None and logs the permission error."""
        save_file = tmp_path / "test_save.json"
        save_file.write_text(json.dumps({"level": 1}))
        monkeypatch.setattr(SaveGameManager, "_get_save_file_path", lambda: str(save_file))

        with patch("builtins.open", side_effect=PermissionError("Access denied")):
            with patch("logging.error") as mock_log:
                result = SaveGameManager.load_game()

        assert result is None
        assert any("Permission denied" in str(c) for c in mock_log.call_args_list)


class TestSaveGameUtilities:
    """Test save game utility functions."""

    def test_save_exists_trace_level(self, tmp_path, monkeypatch):
        """Test save file existence trace_level."""
        save_file = tmp_path / "test_save.json"
        monkeypatch.setattr(SaveGameManager, "_get_save_file_path", lambda: str(save_file))

        # No save file exists initially
        assert not SaveGameManager.save_exists()

        # Create save file
        save_file.write_text(json.dumps({"test": "data"}))

        # Now save file should exist
        assert SaveGameManager.save_exists()

    def test_save_deletion(self, tmp_path, monkeypatch):
        """Test save file deletion."""
        save_file = tmp_path / "test_save.json"
        monkeypatch.setattr(SaveGameManager, "_get_save_file_path", lambda: str(save_file))

        # Create save file
        save_file.write_text(json.dumps({"test": "data"}))

        assert SaveGameManager.save_exists()

        # Delete save file
        result = SaveGameManager.delete_save()
        assert result is True
        assert not SaveGameManager.save_exists()

    def test_save_deletion_nonexistent(self, tmp_path, monkeypatch):
        """Test deletion of nonexistent save file."""
        save_file = tmp_path / "test_save.json"
        monkeypatch.setattr(SaveGameManager, "_get_save_file_path", lambda: str(save_file))

        assert not SaveGameManager.save_exists()

        # Should handle gracefully
        result = SaveGameManager.delete_save()
        assert result is True

    def test_save_timestamp_retrieval(self, tmp_path, monkeypatch):
        """Test save timestamp retrieval."""
        import time

        save_file = tmp_path / "test_save.json"
        monkeypatch.setattr(SaveGameManager, "_get_save_file_path", lambda: str(save_file))

        # No save file exists
        timestamp = SaveGameManager.get_save_timestamp()
        assert timestamp is None

        # Create save file with timestamp
        save_data = {"timestamp": time.time(), "test": "data"}
        save_file.write_text(json.dumps(save_data))

        # Should return formatted timestamp
        timestamp = SaveGameManager.get_save_timestamp()
        assert timestamp is not None
        assert isinstance(timestamp, str)
        assert len(timestamp) > 10  # Should be formatted date string
