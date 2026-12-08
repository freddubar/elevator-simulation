"""The README's figures that drift as the project grows: how many tests, how many rules, the engine's size."""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_the_readme_states_the_current_number_of_tests_and_rules():
    collected = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout
    tests = int(re.search(r"(\d+) tests? collected", collected).group(1))
    rules = len(re.findall(r"^\| [A-Z]\d+ \|", (ROOT / "docs" / "assumptions.md").read_text(), re.M))
    readme = (ROOT / "README.md").read_text()
    engine = sum(len(path.read_text(encoding="utf-8").splitlines()) for path in (ROOT / "elevator").rglob("*.py"))

    # When this fails, update the README's numbers: they are written in four places.
    assert f"# {tests} tests, under a minute" in readme
    assert f"GitHub runs all {tests} tests" in readme
    assert f"({rules} rules, each with who settled it and why)" in readme
    assert f"`elevator/` is the rules engine: {engine} lines of Python in all" in readme
