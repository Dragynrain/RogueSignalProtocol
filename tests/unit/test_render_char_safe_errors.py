"""render_char_safe error paths: logs stay ASCII (root CLAUDE.md section 0) and nothing raises."""

import logging
from unittest.mock import Mock

from rsp.ui.common import render_char_safe


def test_failed_unicode_render_logs_ascii_only(caplog):
    console = Mock()
    console.print = Mock(side_effect=[RuntimeError("bad glyph"), None])

    with caplog.at_level(logging.ERROR):
        render_char_safe(console, 1, 2, "◀", fg=(255, 255, 255))

    messages = [r.getMessage() for r in caplog.records]
    assert messages, "the failure should be logged"
    assert all(m.isascii() for m in messages), messages
    # The fallback draws a plain "?" in the same cell
    assert console.print.call_args_list[-1].args[:3] == (1, 2, "?")


def test_fallback_failure_does_not_raise():
    console = Mock()
    console.print = Mock(side_effect=RuntimeError("console gone"))

    render_char_safe(console, 0, 0, "x")

    assert console.print.call_count == 2
