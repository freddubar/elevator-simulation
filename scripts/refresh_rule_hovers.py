"""Copy each rule's current text into the README's hover text for that rule.

A rule link reads [C10](docs/assumptions.md#c10 "C10: <the rule>"); changing a rule in docs/assumptions.md leaves the
old text in every link to it, and the README test
`test_every_rule_the_readme_names_links_to_its_row_with_the_whole_rule_as_hover_text` fails. Run from the repo root:
python scripts/refresh_rule_hovers.py
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINK = re.compile(r'\[([A-G]\d+)\]\(docs/assumptions\.md#([a-z]\d+) "((?:[^"\\]|\\.)*)"\)')
ROW = re.compile(r'^\| ([A-G]\d+) \| <a id="([a-z]\d+)"></a>([^|]*)\|', re.M)

rules = (ROOT / "docs" / "assumptions.md").read_text(encoding="utf-8")
text = {code: re.sub(r"[`*]", "", rule).strip() for code, anchor, rule in ROW.findall(rules) if anchor == code.lower()}


def refresh(match: re.Match) -> str:
    code, anchor, title = match.groups()
    if code not in text:
        raise SystemExit(f"{code} is not a rule in docs/assumptions.md")
    hover = f"{code}: {text[code]}".replace("\\", "\\\\").replace('"', '\\"')
    if hover != title:
        print(f"{code}: hover text refreshed")
    return f'[{code}](docs/assumptions.md#{anchor} "{hover}")'


readme = ROOT / "README.md"
readme.write_text(LINK.sub(refresh, readme.read_text(encoding="utf-8")), encoding="utf-8")
