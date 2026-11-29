"""Tests that pin down an open problem from issues.md.

A known-issue test asserts the correct, safe behavior, so it fails today. It is a strict xfail: when a fix
lands the test passes, the run fails on "XPASS", and the fix removes the marker and the issues.md entry
together. The root conftest checks that every title names an issues.md heading.
"""

from pathlib import Path

import pytest

ISSUES_FILE = Path(__file__).parents[1] / "issues.md"
REASON_PREFIX = "issues.md: "


def known_issue(title: str, raises: type[BaseException] | tuple[type[BaseException], ...] | None = None):
    """Mark a test as showing the open issue `title` (an issues.md heading). `raises` narrows the failure
    to the exception the issue causes, so an unrelated error still fails the run."""
    return pytest.mark.xfail(strict=True, reason=f"{REASON_PREFIX}{title}", raises=raises)
