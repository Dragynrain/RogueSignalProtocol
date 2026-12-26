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


def _copy_bump_targets(tmp_path):
    import shutil

    targets = _replace_targets() + [
        "README.md",
        "docs/README_DEV.md",
        "packaging/linux/info.aforster.roguesignalprotocol.metainfo.xml",
    ]
    for rel in targets:
        dest = tmp_path / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PROJECT_ROOT / rel, dest)


def test_bump_updates_packaging_that_lags_behind_repo_version(tmp_path):
    """Linux packaging tracks the last published release, so it can lag game_rules.json.

    A bump must still move PKGBUILD, .SRCINFO and AppImageBuilder.yml to the new version.
    """
    import json

    _copy_bump_targets(tmp_path)
    repo_version = json.loads((tmp_path / "game_rules.json").read_text(encoding="utf-8"))["version"]
    pkgbuild = tmp_path / "packaging/linux/PKGBUILD"
    published = re.search(r"^pkgver=(\S+)$", pkgbuild.read_text(encoding="utf-8"), re.M).group(1)
    new_version = "9.8.7"

    bumper = _load_bumper_class()(tmp_path)
    ok = bumper.bump(repo_version, new_version, "release")

    assert ok, bumper.errors
    pk = pkgbuild.read_text(encoding="utf-8")
    assert f"pkgver={new_version}" in pk and f"_vertag={new_version}" in pk
    srcinfo = (tmp_path / "packaging/linux/.SRCINFO").read_text(encoding="utf-8")
    assert f"pkgver = {new_version}" in srcinfo
    assert published not in srcinfo
    appimage = (tmp_path / "packaging/linux/AppImageBuilder.yml").read_text(encoding="utf-8")
    assert f"version: {new_version}" in appimage


def test_bump_updates_presskit_current_version(tmp_path):
    import json

    _copy_bump_targets(tmp_path)
    presskit = tmp_path / "docs/PRESSKIT.md"
    presskit.parent.mkdir(parents=True, exist_ok=True)
    presskit.write_bytes((PROJECT_ROOT / "docs/PRESSKIT.md").read_bytes())
    repo_version = json.loads((tmp_path / "game_rules.json").read_text(encoding="utf-8"))["version"]

    bumper = _load_bumper_class()(tmp_path)
    bumper.bump(repo_version, "9.8.7", "release")

    assert "| Current version | 9.8.7 |" in presskit.read_text(encoding="utf-8")
