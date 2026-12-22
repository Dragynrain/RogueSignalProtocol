#!/usr/bin/env python3
"""
ASCII-only logging check (CLAUDE.md: "Logging = ASCII only").

Windows logging handlers can fail on characters that CP1252 cannot encode, so every
string literal passed to a logging call must be plain ASCII. The scan parses each
source file with `ast`, so it sees multi-line calls, every argument (not just the
first), f-string pieces, `logger.*` / `log.*` calls and `logging.exception`.

The game's MessageLog (TCOD-rendered UI text) is a separate system and may use Unicode.
"""

import ast
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCAN_DIRS = [PROJECT_ROOT / "src", PROJECT_ROOT / "build"]
LOG_METHODS = {"debug", "info", "warning", "error", "critical", "exception", "log"}
LOGGER_NAMES = {"logging", "logger", "log", "_logger", "LOGGER"}


def _is_logging_call(node: ast.Call) -> bool:
    func = node.func
    if not isinstance(func, ast.Attribute) or func.attr not in LOG_METHODS:
        return False
    target = func.value
    if isinstance(target, ast.Name):
        return target.id in LOGGER_NAMES
    # self.logger.info(...) / logging.getLogger(__name__).info(...)
    if isinstance(target, ast.Attribute):
        return target.attr in LOGGER_NAMES
    if isinstance(target, ast.Call) and isinstance(target.func, ast.Attribute):
        return target.func.attr == "getLogger"
    return False


def _non_ascii_literals(node: ast.Call):
    for arg in [*node.args, *(kw.value for kw in node.keywords)]:
        for sub in ast.walk(arg):
            if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                if any(ord(ch) > 127 for ch in sub.value):
                    yield sub.value


def find_violations(source: str, filename: str = "<string>") -> list[tuple[int, str]]:
    """Return (line, literal) for each non-ASCII string literal inside a logging call."""
    violations = []
    for node in ast.walk(ast.parse(source, filename=filename)):
        if isinstance(node, ast.Call) and _is_logging_call(node):
            for literal in _non_ascii_literals(node):
                violations.append((node.lineno, literal))
    return violations


def _source_files():
    for directory in SCAN_DIRS:
        for path in directory.rglob("*.py"):
            # build/ holds PyInstaller work dirs; only scan our own scripts there
            if directory.name == "build" and path.parent != directory:
                continue
            yield path


def test_no_unicode_in_logging_statements():
    files = list(_source_files())
    assert len(files) > 50, "scan found too few files - SCAN_DIRS out of date?"

    report = []
    for path in files:
        for line, literal in find_violations(path.read_text(encoding="utf-8"), str(path)):
            report.append(f"{path.relative_to(PROJECT_ROOT)}:{line}: {literal!r}")

    assert (
        not report
    ), "Non-ASCII characters in logging calls (use [DEATH], ->, [OK] and similar):\n" + "\n".join(
        report
    )


def test_detector_catches_every_call_shape():
    """The scanner itself must flag each form that the older regex checks missed."""
    arrow = "→"
    source = f"""
logging.info(
    f"moved {arrow} there"
)
logging.warning("ok %s", "{arrow}")
logger.info("x {arrow}")
logging.exception("x {arrow}")
logging.info(f"x={{a!r}} " f"{arrow}")
self.logger.error("x {arrow}")
logging.getLogger(__name__).debug("x {arrow}")
message_log.add_message("UI text may use {arrow}")
print("{arrow}")
"""
    lines = sorted({line for line, _ in find_violations(source)})
    assert lines == [2, 5, 6, 7, 8, 9, 10]


if __name__ == "__main__":
    test_no_unicode_in_logging_statements()
    print("[OK] No Unicode in logging statements")
