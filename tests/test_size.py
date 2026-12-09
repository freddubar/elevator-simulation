"""The engine stays small enough to read in one sitting (CODING_STANDARDS.md: prefer deleting to adding)."""

from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent / "elevator"
LIMIT = 850


def python_lines(folder):
    """Every line of every Python file in the folder and its sub-folders, blank and comment lines included."""
    return sum(len(path.read_text(encoding="utf-8").splitlines()) for path in folder.rglob("*.py"))


def test_the_engine_has_at_most_850_lines():
    total = python_lines(ENGINE)

    assert total <= LIMIT, f"elevator/ has {total} lines of Python, over the limit of {LIMIT}"


def test_lines_in_sub_folders_count_too(tmp_path):
    (tmp_path / "rules.py").write_text("a = 1\nb = 2\n")
    (tmp_path / "more").mkdir()
    (tmp_path / "more" / "extra.py").write_text("c = 3\n")

    assert python_lines(tmp_path) == 3
