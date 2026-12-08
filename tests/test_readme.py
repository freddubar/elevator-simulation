"""The README's figures that drift as the project grows: how many tests, how many rules, the engine's size; and the
fairness weight table, whose squares and bold must follow its own figures and whose figures must match the chart."""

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
