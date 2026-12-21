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


def _load_bumper_class():
    import importlib.util

    spec = importlib.util.spec_from_file_location("bump_version", BUMP_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.VersionBumper


def test_replace_in_file_reports_file_without_old_version(tmp_path):
    """A target file that does not contain the old version must be reported, not skipped silently."""
    bumper = _load_bumper_class()(tmp_path)
    (tmp_path / "PKGBUILD").write_text("pkgver=1.0.0\n", encoding="utf-8")

    count = bumper.replace_in_file("PKGBUILD", [("pkgver=1.0.1", "pkgver=1.0.2")])

    assert count == 0
    assert (tmp_path / "PKGBUILD").read_text(encoding="utf-8") == "pkgver=1.0.0\n"
    assert any("PKGBUILD" in e for e in bumper.errors), bumper.errors


def test_replace_in_file_replaces_and_records_no_error(tmp_path):
    bumper = _load_bumper_class()(tmp_path)
    (tmp_path / "PKGBUILD").write_text("pkgver=1.0.1\n", encoding="utf-8")

    count = bumper.replace_in_file("PKGBUILD", [("pkgver=1.0.1", "pkgver=1.0.2")])

    assert count == 1
    assert (tmp_path / "PKGBUILD").read_text(encoding="utf-8") == "pkgver=1.0.2\n"
    assert bumper.errors == []
