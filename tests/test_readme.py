"""The README's figures that drift as the project grows: how many tests, how many rules, the engine's size; the
fairness weight table, whose squares and bold must follow its own figures and whose figures must match the chart; and
the README's order (the brief's points first, next steps last), with every link inside it leading to a heading. Also: every rule a comment or doc cites is in the file it names, and every link between the Markdown files leads to a file that exists."""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULE_ROW = r"^\| ([A-Z]\d+) \|"  # a rule's row in docs/assumptions.md or docs/display-rules.md


def test_the_readme_states_the_current_number_of_tests_and_rules():
    collected = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout
    tests = int(re.search(r"(\d+) tests? collected", collected).group(1))
    rules = len(re.findall(RULE_ROW, (ROOT / "docs" / "assumptions.md").read_text(), re.M))
    readme = (ROOT / "README.md").read_text()
    engine = sum(len(path.read_text(encoding="utf-8").splitlines()) for path in (ROOT / "elevator").rglob("*.py"))

    # When this fails, update the README's numbers: they are written in four places.
    assert f"# {tests} tests, under a minute" in readme
    assert f"GitHub runs all {tests} tests" in readme
    assert f"({rules} rules, each with who settled it and why)" in readme
    assert f"`elevator/` is the rules engine: {engine} lines of Python in all" in readme


SQUARES = "🟩🟨🟧🟥"  # by quarter of the distance from the column's best figure to its worst, within one traffic pattern; a figure on a boundary takes the next square


def test_the_fairness_weight_table_sits_under_its_chart_and_shades_its_own_figures():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    section = readme.split("### Fairness vs efficiency: the fairness weight\n")[1].split("\n### ")[0]
    assert section.index("(docs/figures/weight-tradeoff.svg)") < section.index("| Traffic | Weight |")
    rows, pattern = {}, None
    for line in section.splitlines():
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) != 6 or not re.fullmatch(r"(\*\*)?[\d.]+( \(default\))?(\*\*)?", cells[1]):
            continue
        pattern = cells[0] or pattern
        rows.setdefault(pattern, []).append(cells[1:])
    assert {p: [w.strip("*") for w, *_ in r] for p, r in rows.items()} == {
        p: ["0", "0.25", "0.5", "1 (default)", "2", "4", "8"] for p in ("Morning", "Evening", "Lunchtime")}

    chart = (ROOT / "docs" / "figures" / "weight-tradeoff.svg").read_text(encoding="utf-8")
    for pattern, block in rows.items():
        for column in range(4):
            cells = [re.fullmatch(r"(\*\*)?([\d.]+)(\*\*)? (.)", row[column + 1]).groups() for row in block]
            values = [float(value) for _, value, _, _ in cells]
            best, worst = min(values), max(values)
            for (bold, value, _, square), number, (weight, *_) in zip(cells, values, block):
                assert bool(bold) == (number == best), (pattern, weight, value)
                assert square == SQUARES[min(3, int((number - best) / (worst - best) * 4 + 1e-9))], (pattern, weight, value)
                if column < 2:  # the chart's two panels: average total time, 95th percentile wait
                    figure = ("average total", "mean per-run P95 wait")[column]
                    assert f"{pattern}, weight {weight.strip('*').split()[0]}: {figure} {value}<" in chart


def test_the_readme_shows_the_brief_first_and_next_steps_last():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert re.findall(r"^## (.+)$", readme, re.M) == [
        "What the brief asked, and where it's answered", "Assumptions, simplifications and trade-offs", "How it works",
        "How the results are checked", "How to run it", "Results", "Bonus", "Time spent", "Next steps"]
    bonus = readme.split("\n## Bonus\n")[1].split("\n## ")[0]
    assert re.findall(r"^### (.+)$", bonus, re.M) == [
        "Other schedulers", "Fairness vs efficiency: the fairness weight", "Elevators needed", "Breaking point",
        "The animation"]


def test_every_link_inside_the_readme_leads_to_a_heading():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    anchors = {re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
               for heading in re.findall(r"^#+ (.+)$", readme, re.M)}  # GitHub's rule for a heading's link
    links = re.findall(r"\]\(#([^)]+)\)", readme)
    assert len(links) >= 30  # the brief table alone has more; fewer means the link pattern stopped matching
    assert [link for link in links if link not in anchors] == []


def test_every_link_to_a_file_leads_to_a_file_that_exists():
    # On #56 docs/decisions/ was deleted while the README and docs/assumptions.md still linked to it. Paths written in
    # backticks (CLAUDE.md, docs/agents/domain.md) are not links, so this does not check them.
    tracked = subprocess.run(["git", "ls-files", "*.md"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    links = [(path, target) for path in tracked
             for target in re.findall(r"\]\(([^)#\s]+)", (ROOT / path).read_text(encoding="utf-8"))
             if "://" not in target and not target.startswith("mailto:")]
    assert len(links) >= 10  # 16 on #56; fewer means the link pattern stopped matching
    assert [f"{path} -> {target}" for path, target in links if not ((ROOT / path).parent / target).exists()] == []


CITATION = re.compile(r"\b(assumption|display rule)s?\s+((?:[A-Z]\d+(?:[-–][A-Z]?\d+)?(?:,? and |, )?)+)", re.I)


def test_every_cited_rule_is_in_the_file_its_citation_names():
    # "assumption D7" must be a row of docs/assumptions.md, "display rule E11" of docs/display-rules.md: on #49 a
    # comment still sent the animation rules E1-E5 to docs/assumptions.md after they moved.
    homes = {"assumption": "docs/assumptions.md", "display rule": "docs/display-rules.md"}
    rows = {kind: set(re.findall(RULE_ROW, (ROOT / home).read_text(encoding="utf-8"), re.M)) for kind, home in homes.items()}
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    wrong = []
    for path in (p for p in tracked if p.endswith((".py", ".md", ".html", ".yml", ".toml", ".gitignore"))):
        for word, ids in CITATION.findall((ROOT / path).read_text(encoding="utf-8")):
            kind = word.lower()
            wrong += [f"{path}: {rule} is not in {homes[kind]}" for rule in re.findall(r"[A-Z]\d+", ids) if rule not in rows[kind]]
    assert wrong == []


def test_the_readme_replay_example_gives_cara_e2_and_saves_two_steps_over_nearest_car():
    from elevator.simulation import Config, simulate

    requests = [(1, "Anna", 1, 13), (1, "Ben", 1, 13), (4, "Cara", 6, 9)]
    lowest = simulate(requests, Config(elevators=2)).passengers
    nearest = simulate(requests, Config(elevators=2), "nearest-car").passengers
    assert {p: (r.elevator, r.arrived, r.total) for p, r in lowest.items()} == {
        "Anna": ("E1", 15, 14), "Ben": ("E1", 15, 14), "Cara": ("E2", 14, 10)}
    assert {p: (r.elevator, r.arrived, r.total) for p, r in nearest.items()} == {
        "Anna": ("E1", 17, 16), "Ben": ("E1", 17, 16), "Cara": ("E1", 12, 8)}
