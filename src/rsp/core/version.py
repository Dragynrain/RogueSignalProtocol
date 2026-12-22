"""Centralized version management.

Loads version from game_rules.json - the single source of truth.
All other files should import VERSION from this module.
"""

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# The game (and the packaged exe) chdir to the application directory before importing rsp,
# so game_rules.json is always resolved from the working directory, like every other config file.
GAME_RULES_PATH = Path("game_rules.json")


def _load_version() -> str:
    """Load version from game_rules.json. Fails fast: there is no fallback version."""
    if not GAME_RULES_PATH.exists():
        logger.error("CRITICAL CONFIG ERROR: game_rules.json not found")
        raise FileNotFoundError("Required file game_rules.json is missing")
    with open(GAME_RULES_PATH, encoding="utf-8") as f:
        rules = json.load(f)
    if "version" not in rules:
        logger.error("CRITICAL CONFIG ERROR: 'version' missing from game_rules.json")
        raise KeyError("Required key 'version' missing from game_rules.json")
    version = rules["version"]
    logger.debug("Loaded version %s from %s", version, GAME_RULES_PATH)
    return version


# Load version at module import time
VERSION = _load_version()

# Convenience formatted strings
VERSION_DISPLAY = f"Version {VERSION}"
VERSION_SHORT = VERSION.split()[0] if " " in VERSION else VERSION  # Strips suffix if present


def get_version() -> str:
    """Get the current version string."""
    return VERSION


def get_version_display() -> str:
    """Get the version string formatted for display (e.g., 'Version 1.0.0')."""
    return VERSION_DISPLAY


def get_version_short() -> str:
    """Get just the version number without suffix (strips suffix if present)."""
    return VERSION_SHORT
