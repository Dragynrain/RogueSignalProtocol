"""Every file build/bump-version.py edits must exist, or the bump reports an error and fails."""

import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BUMP_SCRIPT = PROJECT_ROOT / "build" / "bump-version.py"


def _replace_targets() -> list[str]:
    source = BUMP_SCRIPT.read_text(encoding="utf-8")
    return re.findall(r'replace_in_file\(\s*"([^"]+)"', source)


def test_bump_version_has_targets():
    assert _replace_targets(), "no replace_in_file targets found - regex out of date?"


def test_bump_version_targets_exist():
    missing = [p for p in _replace_targets() if not (PROJECT_ROOT / p).exists()]
    assert not missing, f"bump-version.py edits files that do not exist: {missing}"
