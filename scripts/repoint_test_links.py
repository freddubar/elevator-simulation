"""Point every README link to a test at the line where that test starts.

A link reads [text](../tests/<file>.py#L<n> "<test name>") on docs/checks.md, where the README's checks moved (#196);
adding lines above a test moves it, and the README test `test_every_check_on_the_checks_page_links_to_the_first_line_of_its_test` fails. Run from the repo root:
python scripts/repoint_test_links.py
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINK = re.compile(r'\((\.\./|)(tests/test_\w+\.py)#L(\d+) "(test_\w+)"\)')


def repoint(match: re.Match) -> str:
    up, path, line, name = match.groups()
    starts = [n for n, text in enumerate((ROOT / path).read_text(encoding="utf-8").splitlines(), 1) if text.startswith(f"def {name}(")]
    if not starts:
        raise SystemExit(f"{path} has no {name}: the link names a test that is gone")
    if starts[0] != int(line):
        print(f"{path}#L{line} -> #L{starts[0]} ({name})")
    return f'({up}{path}#L{starts[0]} "{name}")'


for page in ("README.md", "docs/checks.md"):
    path = ROOT / page
    path.write_text(LINK.sub(repoint, path.read_text(encoding="utf-8")), encoding="utf-8")
