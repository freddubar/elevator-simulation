"""Write the real number of tests into the README and docs/checks.md.

The README states the total once ("N tests, run by GitHub on every push and pull request."), and docs/checks.md 5.4
gives each row of its table the tests in the files it names, and "The N that play a page in Chrome". A branch that adds a
test, or a merge that brings one in, leaves them stale, and the README tests
`test_the_readme_states_the_current_number_of_tests_and_rules` and `test_each_row_of_section_5_4_counts_the_tests_in_its_files`
fail. Run from the repo root: .venv/bin/python scripts/refresh_test_counts.py
"""

import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README, CHECKS = ROOT / "README.md", ROOT / "docs" / "checks.md"

run = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q"], cwd=ROOT, capture_output=True, text=True,
                     env={**os.environ, "PYTHONPATH": str(ROOT)})
if run.returncode != 0:
    raise SystemExit(f"pytest could not collect the tests:\n{run.stdout[-2000:]}{run.stderr[-2000:]}")
per_file = Counter(re.findall(r"^tests/(test_\w+\.py)::", run.stdout, re.M))

checks = CHECKS.read_text(encoding="utf-8")
start = checks.index("\n## 5.4 ")
end = checks.find("\n## ", start + 1)
section = checks[start:end if end != -1 else len(checks)]
named = re.findall(r"\[`(test_\w+\.py)`\]\(\.\./tests/", section)
missing, unlisted = sorted(set(named) - set(per_file)), sorted(set(per_file) - set(named))
if missing:
    raise SystemExit(f"docs/checks.md 5.4 names test files with no tests: {missing}")
if unlisted:
    raise SystemExit(f"not in any row of docs/checks.md 5.4: {unlisted}: add each to the row of what it tests, and to "
                     "SECTION_5_4_ROWS in tests/test_readme.py")


def row(match: re.Match) -> str:
    """A 5.4 row with its count: the tests in the files its last cell names."""
    files = re.findall(r"`(test_\w+\.py)`", match[3])
    return f"{match[1]}{sum(per_file[name] for name in files)}{match[3]}"


section_now = re.sub(r"^(\| \*\*[^|]+\| )(\d+)( \| \[`test_.*)$", row, section, flags=re.M)
section_now = re.sub(r"The \d+ that play a page in Chrome", f"The {per_file['test_animation_in_browser.py']} that play a page in Chrome",
                     section_now)
readme = README.read_text(encoding="utf-8")
readme_now = re.sub(r"\d+ tests, run by GitHub on every push and pull request\.",
                    f"{sum(per_file.values())} tests, run by GitHub on every push and pull request.", readme)
for path, old, new in ((README, readme, readme_now), (CHECKS, checks, checks.replace(section, section_now))):
    if old != new:
        path.write_text(new, encoding="utf-8")
        print(f"{path.relative_to(ROOT)}: counts refreshed")
