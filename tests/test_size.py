"""The engine stays small enough to read in one sitting (CODING_STANDARDS.md: prefer deleting to adding)."""

from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent / "elevator"
LIMIT = 800


def test_the_engine_has_at_most_800_lines():
    # Every line of every Python file in elevator/, blank and comment lines included.
    total = sum(len(path.read_text(encoding="utf-8").splitlines()) for path in ENGINE.glob("*.py"))

    assert total <= LIMIT, f"elevator/ has {total} lines of Python, over the limit of {LIMIT}"
