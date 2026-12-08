"""The engine stays small enough to read in one sitting (CODING_STANDARDS.md: prefer deleting to adding)."""

from pathlib import Path

import pytest

ENGINE = Path(__file__).resolve().parent.parent / "elevator"
LIMIT = 800


@pytest.mark.xfail(strict=True, reason="elevator/animation.py moves to elevator_display/ once the animation PRs are merged")
def test_the_engine_has_at_most_800_lines():
    # Every line of every Python file in elevator/, blank and comment lines included.
    total = sum(len(path.read_text(encoding="utf-8").splitlines()) for path in ENGINE.glob("*.py"))

    assert total <= LIMIT, f"elevator/ has {total} lines of Python, over the limit of {LIMIT}"
