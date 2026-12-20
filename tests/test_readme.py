"""The README's figures that drift as the project grows: how many tests (in all, and of each kind in the table of
docs/checks.md 5.4), how many rules, the engine's size; 4.3's
fairness weight part, in order (the trade-off between Nearest Car and Round Robin, its figures 4.1's own and 4.5's graphs'
median and 95th percentile waits, those re-run (#209, #214, #221), the formula,
Cara's example recalled with 1.1's picture and re-run at three weights, the
chart, the conclusion, what would make a real trade-off), its figures matching the chart, and the fairest weight's cost
in the average total, read off the chart and re-run for the busier buildings it names; and
the README's order (numbered sections, the brief's checklist last; #196: blocks moved to docs/checks.md,
docs/statistics.md, docs/commands.md and docs/optimizer.md), with every link inside them leading to a heading; the
examples it quotes (the replay example, the passenger passed again and again), re-run;
4.5's breaking point kept short, shown by its graph, its bold line's worst waits re-run, and its elevators graph with the figures the text keeps (the 1-elevator totals, where Nearest Car overtakes) re-run; the result at the top; the tables in 4.1 (with its paired t-tests on docs/statistics.md, one row worked through step by step and re-run, and its two bell curves drawn where the calculation puts each curve, cut-off and shaded part), 4.2 and 4.4, re-run from their commands, and 4.4's answer line's ranges worked out from its table; bold, not colour, with no folded table; the scheduler
names capitalised in every file; and every
check docs/checks.md links to, at its test's first line, named as its file and its name with spaces; section 5's four steps
and their picture, the one table shape of 5.1 to 5.3, 5.2's checks that the comparison is fair, 4.1's questions on how far to trust it, answered in words with its own figures, and 5.4's rows, sorted by what they check, each with its count and test files; 5.5's gaps, with the tests' own sizes; section 3's samples, re-run from their commands, every option of compare, and its picture of the code. Also: every rule a comment or doc cites is in the file it names, and every link between the Markdown files leads to a file that exists."""

import functools
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

from test_invariants import BUILDINGS as RANDOM_BUILDINGS, MOST_ELEVATORS, MOST_FLOORS, MOST_PASSENGERS
from test_served_eventually import BUILDINGS, CROWD_UNTIL, failures

ROOT = Path(__file__).resolve().parent.parent
RULE_ROW = r"^\| ([A-Z]\d+) \|"  # a rule's row in docs/assumptions.md or docs/display-rules.md
RULE_LINK = re.compile(r'\[([A-G]\d+)\]\(docs/assumptions\.md#([a-z]\d+) "((?:[^"\\]|\\.)*)"\)')  # [A4](…#a4 "A4: rule")


PAGES = ("README.md", "docs/checks.md", "docs/statistics.md", "docs/commands.md", "docs/optimizer.md")  # #196: the README and its pages
PAGE_RULE_LINK = re.compile(r'\[([A-G]\d+)\]\(assumptions\.md#([a-z]\d+) "((?:[^"\\]|\\.)*)"\)')  # a rule link on a docs page


def readme_as_read(page: str = "README.md") -> str:
    """The README, or one of its pages, with each rule link shown as its code and each bold figure in a table as the figure, as a reader sees it."""
    text = (ROOT / page).read_text(encoding="utf-8")
    text = (PAGE_RULE_LINK if page.startswith("docs/") else RULE_LINK).sub(r"\1", text)
    # A figure in a table is bold where it shows its part's fact (#196, bold in place of colour): its cell reads as the figure.
    def figures(row: re.Match) -> str:  # a whole bold cell ("10 of 10"), or a bold number inside one ("(**28%**)")
        cells = re.sub(r"(?<=\| )\*\*(\d[^*|]*)\*\*(?= \|)", r"\1", row[0])
        return re.sub(r"\*\*(−?\d[\d.,]*%?x?)\*\*", r"\1", cells)
    text = re.sub(r"^\|.*$", figures, text, flags=re.M)
    return text


def links_as_their_text(text: str) -> str:
    return re.sub(r"\[([^]]+)\]\([^)]*\)", r"\1", text)


@functools.cache
def collected_tests():
    """pytest's list of every test, collected once for the tests below that count them."""
    return subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout


def test_the_readme_states_the_current_number_of_tests_and_rules():
    collected = collected_tests()
    tests = int(re.search(r"(\d+) tests? collected", collected).group(1))
    rules = len(re.findall(RULE_ROW, (ROOT / "docs" / "assumptions.md").read_text(), re.M))
    readme = (ROOT / "README.md").read_text()
    engine = sum(len(path.read_text(encoding="utf-8").splitlines()) for path in (ROOT / "elevator").rglob("*.py"))

    # When this fails, update the README's numbers. The total test count is written once, in section 5 (beside the count
    # of each kind), so two branches that each add a test collide on two lines rather than four (retro of #89).
    assert f"{tests} tests, run by GitHub on every push and pull request." in readme, "run .venv/bin/python scripts/refresh_test_counts.py"
    slides = (ROOT / "site" / "slides" / "index.html").read_text(encoding="utf-8")
    assert re.findall(r"\b\d+ tests\b", readme + slides) == [f"{tests} tests"], "an \"N tests\" phrase outside section 5's total: the README and the slides state the test count only there"
    assert f"({rules} rules, each with who settled it and why)" in readme
    assert f"`elevator/` is the rules engine: {engine} lines of Python in all" in readme


SECTION_5_4_ROWS = {  # docs/checks.md 5.4's rows (the README's 3.4 until #196) (Fred, 2026-12-13, #146: sorted by what they check): what, how it starts, test files
    ("**The rules engine**, by hand", "A few passengers;"): ("test_simulation.py", "test_sky_lobby.py"),
    ("**The rules engine**, at random", "The computer makes up"): ("test_invariants.py", "test_served_eventually.py"),
    ("**The traffic generator**", "The same seed"): ("test_traffic.py",),
    ("**What is shown**: the command line, tables, charts and animation pages", "Each shows"): (
        "test_animation_in_browser.py", "test_animation_page.py", "test_charts.py", "test_command_line.py", "test_experiments.py"),
    ("**The README, the slides and the engine's size**", "Their figures"): ("test_readme.py", "test_slides.py", "test_size.py"),
}


def test_each_row_of_section_5_4_counts_the_tests_in_its_files():
    collected = collected_tests()
    per_file = Counter(re.findall(r"^tests/(test_\w+\.py)::", collected, re.M))
    section = readme_part("## 5.4 Standard software checks", page="docs/checks.md")

    # Every test file is in one row, so a new file cannot go uncounted, and the rows add up to every test.
    assert sorted(f for files in SECTION_5_4_ROWS.values() for f in files) == sorted(per_file)
    assert "All the tests, sorted by what they check; each test is counted once, so the rows add up to the total in the README's section 5." in section
    assert "The total in the README's section 5 is the real number of tests." in section
    assert "| What is tested | How many | Test files |" in section
    assert f"The {per_file['test_animation_in_browser.py']} that play a page in Chrome" in section, "run .venv/bin/python scripts/refresh_test_counts.py"
    rows = [line.split(" | ") for line in section.splitlines() if line.startswith("| **")]
    assert len(rows) == len(SECTION_5_4_ROWS)
    # A short table, then each row's long text in a block of its own below it, in the same order (Fred, 2026-12-13:
    # six columns squeezed the text into many lines).
    blocks = re.findall(r"^(\*\*.+)\n\n- \*\*How:\*\* (.+)\n- \*\*For example:\*\* .+\n- \*\*What it does not prove:\*\* .+$",
                        section, re.M)
    assert len(blocks) == len(SECTION_5_4_ROWS)
    for row, block, ((what, how), files) in zip(rows, blocks, SECTION_5_4_ROWS.items()):
        names = ", ".join(f"[`{f}`](../tests/{f})" for f in files)  # Fred, 2026-12-12 (#135): each row names its test files
        assert row[0].lstrip("| ") == what, what
        assert row[1:] == [str(sum(per_file[f] for f in files)), names + " |"], f"{what}: run .venv/bin/python scripts/refresh_test_counts.py"
        assert block[0] == what and block[1].startswith(how), what


def test_the_fairness_weight_section_quotes_its_chart():
    section = readme_part("### 4.3 Fairness vs efficiency: the fairness weight")
    assert "(docs/figures/weight-tradeoff.svg)" in section
    assert "| Traffic | Weight |" not in section  # the chart replaced the table (Fred, 2026-12-08)
    assert "Ignoring the delay to others" not in section and "89.8" not in section  # Fred, 2026-12-14 (#169): "not very useful"
    assert "morning average total time is 68.14 time steps, against 58.69 at weight 1" in section
    # The worst wait is half of fairness (#147): weight 1's reason to stay the default.
    assert "(morning: 58.18 at weight 0.25, against 58.69), weight 1 a shorter worst wait (morning: **82.2**, against **92.5** at weight 0.25; lunchtime: **98.4**, against **112.2**)" in section
    chart = (ROOT / "docs" / "figures" / "weight-tradeoff.svg").read_text(encoding="utf-8")
    for label in ("Morning, weight 8: average total 68.14<", "Morning, weight 1: average total 58.69<",
                  "Morning, weight 0.25: average total 58.18<", "Morning, weight 1: mean per-run worst wait 82.2<",
                  "Morning, weight 0.25: mean per-run worst wait 92.5<", "Lunchtime, weight 1: mean per-run worst wait 98.4<",
                  "Lunchtime, weight 0.25: mean per-run worst wait 112.2<"):
        assert label in chart, label


def test_the_fairness_section_shows_the_trade_off_between_nearest_car_and_round_robin_first():
    # Fred, 16 Dec (#209): "I dont think that we have really that trade off with out solution", then asked about Nearest
    # Car and Round Robin. The brief's trade-off is between the two simpler schedulers; Lowest Added Time beats both on
    # both; its weight trades the new caller against those already on their way; then what would make a real trade-off.
    section = readme_part("### 4.3 Fairness vs efficiency: the fairness weight")
    order = [section.index("**The trade-off shows between the two simpler schedulers.**"),
             section.index("**What its weight trades is the new passenger against the people already assigned**"),
             section.index("```text\nadded time ="), section.index("(docs/figures/weight-tradeoff.svg)"),
             section.index("**What would make a real trade-off:**")]
    assert order == sorted(order)
    table = section_4_1_table()
    patterns = ("Morning", "Evening", "Lunchtime")
    # #221 (Fred, 16 Dec: the chart "doesn't really show much difference in efficiency"): the median wait and the worst wait
    # first, where the two differ most; the average total and the 95th percentile split the same way, by less.
    names = ("Lowest Added Time", "Nearest Car", "Round Robin")
    measures = {}  # (measure, pattern): each scheduler's figure as the README states it
    for pattern in patterns:
        measures["median", pattern], measures["p95", pattern] = wait_by_load(pattern, "P50"), wait_by_load(pattern, "P95")
        measures["worst", pattern] = {name: table[pattern, name]["Worst wait"] for name in names}
        measures["average", pattern] = {name: table[pattern, name]["Avg total"] for name in names}
    gaps = {}  # how far apart the two simpler schedulers are, as a share of Round Robin's figure
    winners = {"median": "Nearest Car", "average": "Nearest Car", "worst": "Round Robin", "p95": "Round Robin"}
    for (measure, pattern), figures in measures.items():  # "In every pattern", and Lowest Added Time under both on all four
        assert sorted(names, key=lambda name: float(figures[name]))[:2] == ["Lowest Added Time", winners[measure]], (measure, pattern)
        gaps[measure, pattern] = abs(float(figures["Nearest Car"]) / float(figures["Round Robin"]) - 1)
    for pattern in patterns:  # "split the same way, but by less"
        assert gaps["average", pattern] < gaps["median", pattern] and gaps["p95", pattern] < gaps["worst", pattern], pattern
    median, worst, average, p95 = (measures[measure, "Morning"] for measure in ("median", "worst", "average", "p95"))
    whole = {name: f"{float(figure):.0f}" for name, figure in median.items()}
    assert ("efficiency is a short median wait and a low average total time (most passengers served quickly), and fairness is "
            "a low 95th percentile wait and worst wait (nobody left far behind)") in section
    assert ("In every pattern, Nearest Car has the shorter median wait and Round Robin the shorter worst wait (morning: "
            f"{whole['Nearest Car']} against {whole['Round Robin']}, and {worst['Round Robin']} against {worst['Nearest Car']}). "
            "The average total and the 95th percentile wait split the same way, but by less "
            f"({average['Nearest Car']} against {average['Round Robin']}, and {p95['Round Robin']} against {p95['Nearest Car']}). "
            "Nearest Car's slowest passengers pull its average up") in section
    spread = readme_part("### 4.1 The three schedulers compared")  # its bullets on how the waits are spread
    assert f"(average wait 50, median {whole['Nearest Car']})" in spread and f"(average wait 55, median {whole['Round Robin']})" in spread
    assert f"Under Lowest Added Time, the median wait is {whole['Lowest Added Time']}" in spread
    assert (f"Lowest Added Time beats both on all four** (morning: median wait {whole['Lowest Added Time']}, worst "
            f"wait {worst['Lowest Added Time']}, average total {average['Lowest Added Time']}, 95th percentile wait "
            f"{p95['Lowest Added Time']})") in section
    assert "Lowest Added Time makes that trade-off at every call" not in section and "The trade-off is in the worst wait" not in section


def fairest_weight_cost(weights: dict[str, dict[str, list[float]]]) -> float:
    """{pattern: {weight: (average total, worst wait)}} → how far above the lowest average total the weight with the
    shortest worst wait is, in the pattern where that is most."""
    costs = []
    for rows in weights.values():
        fairest = min(rows, key=lambda w: rows[w][1])
        costs.append(rows[fairest][0] - min(average for average, _ in rows.values()))
    return max(costs)


def test_the_fairest_weight_costs_at_most_2_time_steps_in_the_standard_set_up():
    # #209: the weight with the shortest worst wait is at most 2 time steps above the lowest average total, read off the chart.
    chart = (ROOT / "docs" / "figures" / "weight-tradeoff.svg").read_text(encoding="utf-8")
    weights: dict[str, dict[str, list[float]]] = {}
    for pattern, weight, measure, value in re.findall(r"(Morning|Evening|Lunchtime), weight ([\d.]+): (average total|mean per-run worst wait) ([\d.]+)<", chart):
        weights.setdefault(pattern, {}).setdefault(weight, [0.0, 0.0])[measure != "average total"] = float(value)
    assert len(weights) == 3 and all(len(rows) == 7 for rows in weights.values())
    assert fairest_weight_cost(weights) <= 2
    assert ("In every pattern the weight with the shortest worst wait is at most 2 time steps above the lowest average total, "
            "and so it is with 450 passengers or with 2 elevators.") in readme_part("### 4.3 Fairness vs efficiency: the fairness weight")


@pytest.mark.slow
@pytest.mark.parametrize("option", [("--passengers", "450"), ("--elevators", "2")])
def test_the_fairest_weight_costs_at_most_2_time_steps_in_a_busier_building(option):
    # #209 (Fred chose "Yes, one sentence (Recommended)", 16 Dec): the same in busier buildings, re-run from 4.3's commands.
    weights = {}
    for block in command_output("experiment", "weights", *option).split("Traffic: ")[1:]:
        rows = re.findall(r"^([\d.]+)\s+([\d.]+)\s+[\d.]+\s+[\d.]+\s+([\d.]+)$", block, re.M)
        weights[block.split(",")[0]] = {w: [float(average), float(worst)] for w, average, worst in rows}
    assert len(weights) == 3 and fairest_weight_cost(weights) <= 2
    section = readme_part("### 4.3 Fairness vs efficiency: the fairness weight")
    assert f"`python3 -m elevator experiment weights {' '.join(option)}`" in section
    if option == ("--passengers", "450"):  # Fred chose "Add that sentence (Recommended)", 16 Dec: a busy morning favours a lower weight
        morning = weights["morning"]
        assert min(morning, key=lambda w: morning[w][0]) == "0"
        assert (f"With 450 passengers in the morning, weight 0 even has the lowest average total ({morning['0'][0]:.2f} against "
                f"{morning['1'][0]:.2f} at weight 1), at about the same worst wait ({morning['0'][1]:.1f} against {morning['1'][1]:.1f}).") in section


def test_the_fairness_weight_section_opens_with_the_formula_runs_caras_example_and_concludes_after_the_chart():
    # Fred, 14 Dec (#164): the weight introduced through the formula, shown whole (1.1's line, which fits GitHub's
    # page); the example is Cara's from 1.1; "Weight 1 stays the default" is "a conclusion we draw after the graphs".
    from elevator.schedulers import LowestAddedTime
    from elevator.simulation import Config, simulate

    section = readme_part("### 4.3 Fairness vs efficiency: the fairness weight")
    formula = "```text\nadded time = the new passenger's time + weight × (each other passenger's delay, added up)\n```"
    order = [section.index(formula), section.index("| Weight | E1's added time: 8 + weight × 4 | E2's added time: 10 + weight × 0 | Cara gets |"),
             section.index("(docs/figures/weight-tradeoff.svg)"), section.index("**Weight 1 stays the default:")]
    assert order == sorted(order), "formula, then Cara's table, then the chart, then the conclusion"
    for line in ("| 0 | 8 + 0 × 4 = 8 | 10 | E1 |", "| 0.25 | 8 + 0.25 × 4 = 9 | 10 | E1 |", "| 1 (default) | 8 + 1 × 4 = 12 | 10 | E2 |"):
        assert line in section, line
    assert "At weight 0, Cara arrives at step 12 and Anna and Ben at step 17. At weight 1, Cara arrives at step 14 and Anna and Ben at step 15." in section
    # Fred, 2026-12-14 (#169): "What does the 8 refer to?"; and Cara's example "back in this section as well", 1.1's picture.
    assert ("The weight says how much one time step of delay to someone else counts, against one time step of the new "
            "passenger's own time: at weight 0 it counts for nothing, at 1 (the default) the same, and at 8 (the highest "
            "weight in the chart further down) eight times as much.") in section
    recap = ("Cara's example from [1.1](#11-lowest-added-time), recalled: Anna and Ben are riding E1 up from floor 1 to floor 13 "
             "when, at step 4, Cara calls from floor 6, going to floor 9. The scheduler tries her in each elevator:")
    picture = re.search(r"!\[Cara's example as a tree\.[^]]*\]\(docs/figures/cara-tries\.svg\)", section)
    assert picture and picture[0] in readme_part("### 1.1 Lowest Added Time"), "4.3 shows 1.1's picture, as 1.1 does"
    assert section.index(formula) < section.index(recap) < picture.start() < order[1]

    cara = [(1, "Anna", 1, 13), (1, "Ben", 1, 13), (4, "Cara", 6, 9)]
    def run(weight, requests=cara):
        return simulate(requests, Config(elevators=2), LowestAddedTime(weight=weight)).passengers
    assert {p.arrived for p in run(1, cara[:2]).values()} == {15}  # Anna and Ben with nobody else
    runs = {w: run(w) for w in (0, 0.25, 1)}
    # Own time counted from her call (step 4), as in 1.1; in E1 she delays Anna and Ben 2 steps each: 4 in all.
    assert {w: (r["Cara"].elevator, r["Cara"].total, r["Cara"].arrived, r["Anna"].arrived, r["Ben"].arrived)
            for w, r in runs.items()} == {0: ("E1", 8, 12, 17, 17), 0.25: ("E1", 8, 12, 17, 17), 1: ("E2", 10, 14, 15, 15)}


def test_the_readme_is_numbered_with_the_brief_last():
    # Owner, 2026-12-09 (#79): numbered sections, the Bonus parts inside Results, the brief's checklist at the very bottom.
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    # Fred, 2026-12-16 (#196): How it works first, the assumptions after it, the results before the checks.
    assert re.findall(r"^## (.+)$", readme, re.M) == [
        "1. How it works", "2. Assumptions, simplifications and trade-offs", "3. How to run it", "4. Results",
        "5. How the results are checked", "6. Time spent", "7. Next steps", "8. What the brief asked, and where it's answered"]
    assumptions = readme.split("\n## 2. Assumptions, simplifications and trade-offs\n")[1].split("\n## ")[0]
    assert re.findall(r"^### (.+)$", assumptions, re.M) == ["2.1 Simplifications: what the model leaves out", "2.2 Trade-offs"]
    results = readme.split("\n## 4. Results\n")[1].split("\n## ")[0]
    assert re.findall(r"^### (.+)$", results, re.M) == [
        "4.1 The three schedulers compared", "4.2 In other buildings", "4.3 Fairness vs efficiency: the fairness weight",
        "4.4 Express elevators and a sky lobby", "4.5 Elevators needed and the breaking point",
        "4.6 Known limits"]  # Fred, 2026-12-13 (#147): the brief's measure, the brief's bonuses, then my own questions
    checks = readme.split("\n## 5. How the results are checked\n")[1].split("\n## ")[0]
    assert "\n### " not in checks and len(checks.split()) < 400, "section 5 is short; its tables are on docs/checks.md"
    page = (ROOT / "docs" / "checks.md").read_text(encoding="utf-8")
    assert re.findall(r"^## (.+)$", page, re.M) == [  # Fred, 2026-12-12 (#130): sorted by criterion
        "5.1 The brief's rules: they must hold in every run", "5.2 The brief's measure: total time per passenger",
        "5.3 My own criteria", "5.4 Standard software checks", "5.5 What is not checked"]


def headings(page: str) -> set[str]:
    """Each heading's link in a Markdown file, by GitHub's rule."""
    text = (ROOT / page).read_text(encoding="utf-8")
    return {re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-") for heading in re.findall(r"^#+ (.+)$", text, re.M)}


def test_every_link_inside_the_readme_leads_to_a_heading():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    links = re.findall(r"\]\(#([^)]+)\)", readme)
    assert len(links) >= 30  # the brief table alone has more; fewer means the link pattern stopped matching
    assert [link for link in links if link not in headings("README.md")] == []


def test_every_link_between_the_readme_and_its_pages_leads_to_a_heading():
    # #196: the README's blocks moved to pages in docs/; a link to a heading there, or back, must find it.
    wrong = []
    for page in PAGES:
        text = re.sub(r"```.*?```", "", (ROOT / page).read_text(encoding="utf-8"), flags=re.S)
        for target, anchor in re.findall(r"\]\(([\w./-]*\.md)#([^)\s]+)\)", text):
            linked = (Path(page).parent / target).as_posix().removeprefix("docs/../")
            wrong += [f"{page} -> {target}#{anchor}"] if anchor not in headings(linked) and not re.fullmatch(r"[a-g]\d+", anchor) else []
        wrong += [f"{page} -> #{anchor}" for anchor in re.findall(r"\]\(#([^)]+)\)", text) if anchor not in headings(page)]
        wrong += [f"{page}: a placeholder left in" for _ in re.findall(r"@@[A-Z -]+@@", text)]
    assert wrong == []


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
    # #169 review: they call at step 1 and board at step 2, so 1.1 says they "call … and get E1", not "get into E1" at step 1.
    assert "At step 1, Anna and Ben call from floor 1, both going to floor 13, and get E1." in readme_part("### 1.1 Lowest Added Time")
    assert (lowest["Anna"].boarded, lowest["Ben"].boarded) == (2, 2)
    assert {p: (r.elevator, r.arrived, r.total) for p, r in lowest.items()} == {
        "Anna": ("E1", 15, 14), "Ben": ("E1", 15, 14), "Cara": ("E2", 14, 10)}
    assert {p: (r.elevator, r.arrived, r.total) for p, r in nearest.items()} == {
        "Anna": ("E1", 17, 16), "Ben": ("E1", 17, 16), "Cara": ("E1", 12, 8)}


def test_the_passed_over_example_is_the_example_file_and_holds_under_round_robin_overbooking_weight_0_and_one_elevator():
    # Independent review, 10 Dec (#99): nothing bounded her wait. #110: Lowest Added Time bounded it with 2 or more
    # elevators; #126: no overbooking (C12) bounds it at every weight; #117: the README's small example, published.
    import csv
    from elevator.schedulers import LowestAddedTime
    from elevator.simulation import Config, simulate

    def requests(until, size=8):
        # #211 (Fred, 16 Dec: the crowd "way too close to her floor"; "call the elevator sooner so that they are showing as
        # waiting"): the crowd in the lobby, Jenny at floor 6, each group calling before the elevators are back.
        groups = [(t, f"g{k}-{i}", 1, 10) for k, t in enumerate([0, *range(12, until, 20)], start=1) for i in range(1, size + 1)]
        return sorted(groups + [(1, "Jenny", 6, 10)], key=lambda row: row[0])

    def jenny_waits(scheduler, until=1000, elevators=2):
        return simulate(requests(until), Config(elevators=elevators, floors=10, capacity=4), scheduler).passengers["Jenny"].wait

    with open(ROOT / "examples" / "jenny-passed-over.csv", newline="") as file:
        rows = [(int(r["time"]), r["id"], int(r["source"]), int(r["dest"])) for r in csv.DictReader(file)]
    assert rows == requests(1000)
    assert (jenny_waits("round-robin"), jenny_waits("round-robin", until=3000)) == (1015, 3015)
    assert (jenny_waits("lowest-added-time"), jenny_waits("lowest-added-time", until=3000)) == (26, 26)
    assert (jenny_waits(LowestAddedTime(weight=0)), jenny_waits(LowestAddedTime(weight=0), until=3000)) == (26, 26)
    # The check switched off (#211): Lowest Added Time passes her as long as Round Robin, her elevator full at each visit.
    overbooking = simulate(requests(1000), Config(elevators=2, floors=10, capacity=4), LowestAddedTime(allow_overbooking=True))
    passed = [(e.time, e.elevator) for e in overbooking.events if e.passenger == "Jenny" and e.kind == "left_behind"]
    assert passed[:3] == [(7, "E1"), (27, "E1"), (47, "E1")] and {elevator for _, elevator in passed} == {"E1"}
    assert (overbooking.passengers["Jenny"].wait,
            jenny_waits(LowestAddedTime(allow_overbooking=True), until=3000)) == (1015, 3015)
    # One elevator, with groups of 4 so it keeps up (8 a trip would be too many for anyone): every scheduler gives it
    # every call, nobody else waits more than 9, and Jenny's wait grows with the run: no other elevator to send them to.
    for name in ("round-robin", "nearest-car", "lowest-added-time"):
        waits = []
        for until in (300, 1000):
            passengers = simulate(requests(until, size=4), Config(elevators=1, floors=10, capacity=4), name).passengers
            assert max(r.wait for who, r in passengers.items() if who != "Jenny") <= 9
            waits.append(passengers["Jenny"].wait)
        assert waits == [315, 1015], name
    readme = readme_as_read()  # #120: the example moved to 2.3, in bullets, under the brief's goal it tests
    for line in [
        "- **The building**: 2 elevators of capacity 4, 10 floors.",
        "- **The crowd**: 8 people call from floor 1 at time 0, then at time 12 and every 20 time steps until time 1,000, all "
        "going to floor 10. 20 steps is one elevator's round trip, so each new group calls while the elevators are on their way "
        "back down and is waiting when they reach floor 1.",
        "- **Jenny** calls from floor 6 at time 1, also going to floor 10.",
        "She waits 1,015 time steps, until the groups stop; if they went on to time 3,000, she would wait 3,015.",
        "E1 fills up at floor 1 on every trip and passes her full, as under Round Robin: she waits 1,015 time steps, and 3,015 "
        "if the groups go on to time 3,000.",
        "She boards E1 at time 27, having waited 26 time steps, and still 26 if the groups go on to time 3,000.",
        "- **Where it cannot help**: with a single elevator no scheduler can help her: there is no other elevator to send "
        "newcomers to.",
        "**Someone whose elevator keeps arriving full** ([watch it]"
        "(https://freddubar.github.io/elevator-simulation/passed-over/?follow=Jenny)):",
    ]:
        assert line in readme, line


@pytest.mark.slow  # the crowd's backlog to time 3,000 takes a while to clear
def test_the_nearest_car_bullet_in_section_1_3_is_what_its_run_does():
    # Fred, 16 Dec (#196): "Could we also show Jenny's example for both the Round Robin and th Nearest Car": under Nearest Car
    # she is taken at time 7, and the crowd is passed instead, its last group waiting longer the longer the groups go on.
    from collections import Counter
    from elevator.simulation import Config, simulate

    def times(until):
        return [0, *range(12, until, 20)]  # #211: the crowd in the lobby, Jenny at floor 6

    def run(until):
        groups = [(t, f"g{k}-{i}", 1, 10) for k, t in enumerate(times(until), start=1) for i in range(1, 9)]
        return simulate(sorted(groups + [(1, "Jenny", 6, 10)], key=lambda row: row[0]), Config(elevators=2, floors=10, capacity=4), "nearest-car")

    def last_group_waits(result, until):
        last = len(times(until))
        return max(r.wait for who, r in result.passengers.items() if who.startswith(f"g{last}-"))

    short, long = run(1000), run(3000)
    jenny = [(e.time, e.kind, e.elevator) for e in short.events if e.passenger == "Jenny"]
    assert jenny[:4] == [(1, "assigned", "E1"), (7, "left_behind", "E1"), (7, "assigned", "E2"), (13, "boarded", "E2")]
    assert short.positions[7][1] == 1 and short.positions[6][1] == 1  # E2 still idle at floor 1 when her new call comes
    first = Counter(e.elevator for e in short.events if e.kind == "assigned" and e.passenger != "Jenny"
                    and e.time == times(1000)[int(e.passenger[1:].split("-")[0]) - 1])
    waits = (last_group_waits(short, 1000), last_group_waits(long, 3000))
    assert all(r.wait <= waits[0] for r in short.passengers.values())  # the last group waits longest
    assert (f"But Nearest Car sends nearly every call from floor 1 to E2 ({first['E2']} of the {sum(first.values())} first calls), "
            f"so the crowd piles up behind it: someone in the last group waits {waits[0]:,} time steps, and {waits[1]:,} if the "
            "groups go on to time 3,000.") in readme_as_read()


def test_the_no_overbooking_example_in_section_1_3_is_what_the_run_does():
    # Fred, 12 Dec (#126): no overbooking (C12) replaces the multiplier; 1.1 shows one formula line, 1.3 the second group.
    # Jenny calls at 1 after the first group filled both elevators: E1 passes her at 7. At 12 the second group calls at
    # floor 1: E1 has 3 seats left for it (Jenny is assigned from floor 6), E2 has 4, so 3 go to E1 and 5 to E2; E2's 5th is
    # left behind at floor 1 at 22, and Jenny boards E1 at 27 (#211: the lobby building).
    from elevator.simulation import Config, simulate
    result = simulate(jenny_example(), Config(elevators=2, floors=10, capacity=4), "lowest-added-time")
    jenny = [(e.time, e.kind, e.elevator) for e in result.events if e.passenger == "Jenny"]
    assert jenny[:4] == [(1, "assigned", "E1"), (7, "left_behind", "E1"), (7, "assigned", "E1"), (27, "boarded", "E1")]
    second = sorted(e.elevator for e in result.events if e.kind == "assigned" and e.time == 12)
    assert second == ["E1"] * 3 + ["E2"] * 5
    behind = [e.passenger for e in result.events if e.kind == "left_behind" and e.passenger.startswith("g2-")]
    assert len(behind) == 1 and [(e.time, e.floor) for e in result.events if e.passenger == behind[0] and e.kind == "left_behind"] == [(22, 1)]
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "```text\nadded time = the new passenger's time + weight × (each other passenger's delay, added up)\n```" in readme
    # #196: the example shorter, in words: 3 of the second group to E1 beside Jenny, 5 to E2, the fifth left behind.
    assert ("When the next group of 8 calls at time 12, no overbooking sends only 3 of them to E1, so none takes her seat, and 5 "
            "to E2, where the fifth is left behind for a later trip.") in readme


@pytest.mark.slow
def test_the_breaking_point_is_a_short_fact_shown_by_its_graph_and_its_bold_line_matches_a_fresh_run():
    # Fred, 2026-12-13 (#157): "It is an obvious fact. I jsut wanted to point it out as a fun fact"; #161: "isn't 5.5 and
    # 5.6 kind of the same things? Couldnt we combine them both?"; #165: "I think the graphs worked better here than the
    # tables. No need for too many graphs though." The bold line's worst waits at 600 passengers, from `experiment load`
    # at 100 and 600 passengers only (the breaking points are rule F7 on its full output: about 20 seconds, too slow here).
    whole = readme_part("### 4.5 Elevators needed and the breaking point")
    label = "**More passengers, the same 3 elevators: the breaking point.**"
    section = whole[whole.index(label):whole.index("**Fewer or more elevators, the same 300 passengers.**")]
    assert len(section.split()) < 200 and "\n|" not in section
    assert images(section) == ["docs/figures/breaking-point.svg"]
    # "With 5 elevators (right), they stay under 150 time steps": the graph's 5-elevator points, as drawn
    five = [float(v) for v in re.findall(r'aria-label="[\w ]+, 5 elevators, \d+ passengers: mean per-run P95 wait ([\d.]+)"',
                                         (ROOT / "docs" / "figures" / "breaking-point.svg").read_text(encoding="utf-8"))]
    assert len(five) == 18 and max(five) < 150 and "With 5 elevators (right), they stay under 150 time steps up to 600 passengers." in section
    fresh = command_output("experiment", "load", "--loads", "100,600")
    worst = {}  # {scheduler: [worst wait at 600 passengers in each pattern]}
    for scheduler, figures in re.findall(r"^([a-z-]+):\n.*?^600 +[\d.]+ +[\d.]+ +[\d.]+ +([\d.]+)", fresh, re.M | re.S):
        worst.setdefault(scheduler, []).append(float(figures))
    lowest, nearest, robin = ([f"{figure:,.0f}" for figure in sorted(worst[name])]
                              for name in ("lowest-added-time", "nearest-car", "round-robin"))
    assert all(len(figures) == 3 for figures in worst.values())
    assert (f"Lowest Added Time's long waits stay the shortest in every pattern (worst wait {lowest[0]} to {lowest[-1]} time "
            f"steps, against {robin[0]} to {robin[-1]} for Round Robin and {nearest[0]} to {nearest[-1]} for Nearest Car)") in whole
    assert all(min(column) == column[0] for column in zip(*worst.values()))  # "Lowest Added Time's long waits stay the shortest"
    assert ("Nearest Car at 500 passengers in every pattern, Round Robin at 600, and Lowest Added Time at 600 in morning and "
            "lunchtime traffic (in evening traffic it has not broken by 600)") in section


def test_every_rule_the_readme_names_links_to_its_row_with_the_whole_rule_as_hover_text():
    # Owner, 11 Dec: hovering a rule code in the README shows the rule; clicking it opens its row in the rules file.
    rules = (ROOT / "docs" / "assumptions.md").read_text(encoding="utf-8")
    text = {code: re.sub(r"[`*]", "", rule).strip()
            for code, anchor, rule in re.findall(r'^\| ([A-G]\d+) \| <a id="([a-z]\d+)"></a>([^|]*)\|', rules, re.M)
            if anchor == code.lower()}
    assert len(text) == len(re.findall(RULE_ROW, rules, re.M)), "every rule's row starts its text with <a id=\"its code\">"
    for page in PAGES:  # #196: and the pages the README's blocks moved to
        written = re.sub(r"```.*?```", "", (ROOT / page).read_text(encoding="utf-8"), flags=re.S)
        pattern = PAGE_RULE_LINK if page.startswith("docs/") else RULE_LINK
        links = pattern.findall(written)
        assert links or page in ("docs/statistics.md", "docs/commands.md", "docs/optimizer.md"), f"{page} names no rule"
        for code, anchor, title in links:
            assert anchor == code.lower() and code in text, f"{page}: {code} links to #{anchor}"
            expected = f"{code}: {text[code]}".replace("\\", "\\\\").replace('"', '\\"')
            assert title == expected, f"{page}: {code}'s hover text is not the rule as it reads now: run python scripts/refresh_rule_hovers.py"
        bare = re.findall(r"(?<![\w#/\[-])([A-DFG]\d{1,2})(?![\w\]])", pattern.sub("", written))
        assert [code for code in bare if code in text] == [], f"{page}: a rule named without its link"


def jenny_example() -> list[tuple[int, str, int, int]]:
    """examples/jenny-passed-over.csv, the README's example in 1.3, as request rows."""
    import csv

    with open(ROOT / "examples" / "jenny-passed-over.csv", newline="") as file:
        return [(int(r["time"]), r["id"], int(r["source"]), int(r["dest"])) for r in csv.DictReader(file)]


def readme_part(heading: str, raw: bool = False, page: str = "README.md") -> str:
    """The README (or a page) from a heading to the next heading of the same or a higher level, as a reader sees it, or as written."""
    text = (ROOT / page).read_text(encoding="utf-8") if raw else readme_as_read(page)
    level = heading.split(" ")[0]
    start = text.index(f"\n{heading}\n")
    stop = re.search(rf"\n#{{1,{len(level)}}} ", text[start + 1:])
    return text[start: start + 1 + stop.start()] if stop else text[start:]


KNOWN_LIMITS = ("**Speed under heavy overload.**", "**Under Round Robin or Nearest Car, or with a single elevator, someone further along can be passed again and again**",
                "**No upper limit on a request's time**")


def test_the_known_limits_are_findings_at_the_end_of_results_not_assumptions():
    # Fred, #122: "those are conclusions that we made after trying the algorithm"
    assumptions = readme_part("## 2. Assumptions, simplifications and trade-offs")
    limits = readme_part("### 4.6 Known limits")
    results = readme_part("## 4. Results")
    assert "Known limits" not in assumptions and not any(limit in assumptions for limit in KNOWN_LIMITS)
    assert all(limit in limits for limit in KNOWN_LIMITS)
    assert results.rstrip().endswith(limits.split("\n### ")[-1].rstrip()), "4.6 is the last part of Results"


HOW_IT_WORKS_OPENING = """## 1. How it works

Each time step, in this order:

- **Calls are assigned.** Each call made at this time step goes to one elevator straight away. No scheduler sees a call before it is made.
- **Each elevator does one thing**: it moves one floor, or stops at a floor (doors open, people get off, people get on, doors close, all in one time step), or stays where it is when idle.

The rules the elevators follow:

- **They sweep**: an elevator keeps going one way while it has stops ahead, then turns.
- **A passenger boards only an elevator going their way**, or an idle one.
- **When an elevator is full**, whoever does not fit is left behind and calls again at once. Their wait still counts from their first call.

How a passenger's time is counted:

- **Wait**: from their first call to the end of the stop where they board.
- **Travel**: from then to the end of the stop where they get off.
- **Total time**: wait + travel.
- **A worked example**: one elevator, and a passenger going from floor 1 to floor 5 at time 0, waits 1 time step and travels 5: 6 in all.

### 1.1"""


def test_how_it_works_opens_with_the_approved_lists_and_3_5_shows_a_run_and_design_says_what_every_file_does():
    # Fred, #122, round 2: "Yes, as written"; the code layout moves to "New 4.8 Where the code is". #134 (4.5 folded
    # in, so 4.8 is now 4.7), round 1: "Drawn picture"; round 2: the picture and a sentence per file "Yes, as in the draft".
    import html

    assert HOW_IT_WORKS_OPENING in readme_as_read()
    # #196: the brief has no such example (independent review, 16 Dec), and the file list moved to docs/design.md
    assert "The brief's example" not in readme_as_read()
    where = readme_part("## Every file, in plain words", page="docs/design.md")
    picture_part = readme_part("### 3.5 Where the code is")
    assert "Every file, in plain words: [docs/design.md](docs/design.md#every-file-in-plain-words)." in picture_part
    files = [path.name for package in ("elevator", "elevator_tools") for path in sorted((ROOT / package).iterdir())
             if path.suffix in (".py", ".html")]
    for name in files:
        assert re.search(rf"^\s+{re.escape(name)}\s+\S", where, re.M), f"{name} on a line of its own, with what it does"
    description = re.search(r"!\[([^\]]+)\]\(docs/figures/code-layout\.svg\)", picture_part).group(1)
    picture = (ROOT / "docs" / "figures" / "code-layout.svg").read_text(encoding="utf-8")
    assert html.unescape(re.search(r"<title>(.*?)</title>", picture).group(1)) == description
    shown = re.findall(r"\b([a-z_]+\.py)\b", " ".join(re.findall(r"<text[^>]*>([^<]*)</text>", picture)))
    assert set(shown) == {"cli.py", "inputs.py", "traffic.py", "simulation.py", "schedulers.py", "sweep.py", "model.py",
                          "reports.py", "animation.py", "comparison.py", "experiments.py", "charts.py"}
    assert set(shown) <= set(files) and all(name in description for name in shown)


@pytest.mark.slow
def test_section_3_shows_what_each_command_really_prints_and_lists_its_real_commands_and_options(tmp_path):
    # Fred, #134, round 1: "Table first": the four commands in a table, then each with a sample of its real output.
    import os

    def output(*arguments: str) -> str:  # from an empty folder, so `run` prints the default output/ paths
        return subprocess.run([sys.executable, "-m", "elevator", *arguments], cwd=tmp_path, capture_output=True,
                              text=True, check=True, env={**os.environ, "PYTHONPATH": str(ROOT)}).stdout

    part = readme_part("## 3. How to run it")
    run_sample, positions_sample, compare_sample = re.findall(r"```text\n(.*?)```", part, re.S)
    assert run_sample == output("run", str(ROOT / "examples" / "brief_sample.csv"))
    # #196: positions.csv's first rows, the brief's first output
    written = (tmp_path / "output" / "positions.csv").read_text(encoding="utf-8").splitlines()
    assert [line.strip() for line in positions_sample.strip().splitlines()] == written[:5]
    assert compare_sample in output("compare", "--pattern", "morning")
    commands = readme_as_read("docs/commands.md")
    (weights_sample,) = re.findall(r"```text\n(.*?)```", commands, re.S)
    assert weights_sample in output("experiment", "weights", "--pattern", "morning")
    overview = part.split("\n### ")[0]
    commands = re.search(r"\{([a-z,-]+)\}", output("--help")).group(1).split(",")
    assert re.findall(r"^\| \[`([a-z-]+)", overview, re.M) == commands
    experiments = re.search(r"\n\s+\{([a-z,-]+)\}", output("experiment", "--help")).group(1).split(",")  # the NAME choices
    assert re.findall(r"^\| `([a-z-]+)` \|", readme_part("## Try one setting at several values: `experiment`", page="docs/commands.md"), re.M) == experiments
    # #196: every option compare takes is in its table (the review found --schedulers and --out-dir missing)
    compare_options = re.findall(r"^  (--[a-z-]+)", output("compare", "--help"), re.M)
    table = readme_part("## Compare the schedulers: every option", page="docs/commands.md")
    shown = {option for row in re.findall(r"^\| `([^`]+)`", table, re.M) for option in re.findall(r"--[a-z-]+", row)}
    assert sorted(set(compare_options) - {"--help"}) == sorted(shown)
    assert "`--sky-lobby 20`" in readme_part("## Try one setting at several values: `experiment`", page="docs/commands.md")
    charts = re.findall(r"\(docs/figures/((?:main-result|weight-tradeoff|breaking-point|elevators-needed|wait-by-load-\w+)\.svg)\)", readme_as_read())
    assert len(charts) == 7 and "seven SVG files" in overview
    assert "the README's seven charts again" in readme_part("## Redraw the README's charts: `charts`", page="docs/commands.md")


def test_section_1_3_shows_the_page_itself_when_both_pass_jenny_and_when_lowest_added_time_takes_her():
    # Fred, #124: "Time 4 and time 238", screenshots of the page, not a redrawing. The runs decide the two moments: both
    # buildings first leave Jenny behind at the same step (7), and Lowest Added Time boards her (27, the lobby building, #211).
    from elevator.simulation import Config, simulate

    # #211: the page shows Lowest Added Time with overbooking allowed beside it; the overbooking one passes her at 27 too.
    from elevator.schedulers import LowestAddedTime

    runs = {name: simulate(jenny_example(), Config(elevators=2, floors=10, capacity=4), scheduler)
            for name, scheduler in (("lowest-added-time-overbooking", LowestAddedTime(allow_overbooking=True)),
                                    ("lowest-added-time", LowestAddedTime()))}
    left_behind = {name: [e.time for e in run.events if e.passenger == "Jenny" and e.kind == "left_behind"] for name, run in runs.items()}
    moments = (left_behind["lowest-added-time-overbooking"][0], runs["lowest-added-time"].passengers["Jenny"].boarded)
    assert moments == (7, 27)
    assert left_behind["lowest-added-time"] == [7] and left_behind["lowest-added-time-overbooking"][1] == 27
    part = readme_part("### 1.3 How Lowest Added Time meets the brief")
    shots = re.findall(r"!\[[^\]]+\]\((docs/figures/[\w.-]+)\)", part)
    assert shots == [f"docs/figures/passed-over-{t}.png" for t in moments]
    assert all((ROOT / shot).read_bytes().startswith(b"\x89PNG") for shot in shots)
    assert not (ROOT / "docs" / "figures" / "passed-over.svg").exists(), "the redrawing is gone"


def test_section_1_1_shows_caras_example_as_a_picture_in_the_pages_look():
    # #128: the Mermaid boxes became a picture with the page's square elevators; its description was approved word for word,
    # on the README's clock. Each try's stops are re-run: Nearest Car sends Cara to E1, Lowest Added Time to E2.
    from elevator.simulation import Config, simulate

    requests = [(1, "Anna", 1, 13), (1, "Ben", 1, 13), (4, "Cara", 6, 9)]
    in_e1, in_e2 = (simulate(requests, Config(elevators=2), name).passengers for name in ("nearest-car", "lowest-added-time"))
    assert (in_e1["Cara"].elevator, in_e2["Cara"].elevator) == ("E1", "E2")
    stops = [f"Step {in_e1['Cara'].boarded}: Cara gets on", f"Step {in_e1['Cara'].arrived}: Cara gets off",
             f"Step {in_e1['Anna'].arrived}: Anna and Ben get off", f"(step {in_e2['Anna'].arrived} without Cara)",
             f"Step {in_e2['Cara'].boarded}: Cara gets on", f"Step {in_e2['Cara'].arrived}: Cara gets off"]
    assert stops == ["Step 8: Cara gets on", "Step 12: Cara gets off", "Step 17: Anna and Ben get off",
                     "(step 15 without Cara)", "Step 10: Cara gets on", "Step 14: Cara gets off"]
    description = (
        "Cara's example as a tree. Step 4: Cara calls at floor 6, going to floor 9; E1 is at floor 3 going up with Anna "
        "and Ben, going to floor 13; E2 is idle at floor 1. Try E1: Cara gets on at step 8 and off at step 12, and Anna "
        "and Ben get off at step 17 instead of 15; added time 8 + 4 = 12. Try E2: Cara gets on at step 10 and off at "
        "step 14; added time 10 + 0 = 10. 10 is less than 12: Cara gets E2."
    )
    part = readme_part("### 1.1 Lowest Added Time")
    assert f"![{description}](docs/figures/cara-tries.svg)" in part
    assert "```mermaid" not in (ROOT / "README.md").read_text(encoding="utf-8")
    picture = (ROOT / "docs" / "figures" / "cara-tries.svg").read_text(encoding="utf-8")
    for line in ["Step 4: Cara calls at floor 6, going to floor 9", *stops, "Added time: 8 + 4 = 12",
                 "Added time: 10 + 0 = 10", "10 is less than 12: Cara gets E2"]:
        assert f">{line}</text>" in picture, line


def command_output(*arguments: str) -> str:
    return subprocess.run([sys.executable, "-m", "elevator", *arguments], cwd=ROOT, capture_output=True, text=True,
                          check=True).stdout


def pattern_tables(part: str, strip: bool = True) -> dict[str, list[list[str]]]:
    """Each table under a **Morning**, **Evening** or **Lunchtime** label in a README part (#155: one table per pattern):
    its heading row, then each row, as cells. `strip=False` for a raw part, whose cells may hold colour markup."""
    tables = {}
    for pattern, lines in re.findall(r"^\*\*(Morning|Evening|Lunchtime)\*\*\n\n((?:\|.*\n?)+)", part, re.M):
        rows = [[cell.strip() for cell in line.strip()[1:-1].split(" | " if strip else "|")] for line in lines.splitlines()]
        tables[pattern] = [rows[0], *rows[2:]]
    return tables


@pytest.mark.slow
def test_the_median_and_95th_percentile_waits_4_3_quotes_from_4_5s_graphs_match_a_fresh_run():
    # #214 (code review), #221: 4.3 and slide 7 read them off the committed graphs, which the chart tests draw from 1 run only.
    from elevator.simulation import Config
    from elevator_tools.experiments import Traffic, load
    patterns = ("Morning", "Evening", "Lunchtime")
    fresh = load([Traffic(pattern.lower(), 300, 1800, 10) for pattern in patterns], [300], Config())  # the standard set-up
    for pattern, lines in zip(patterns, fresh):
        for percentile, field in (("P50", "wait_median"), ("P95", "wait_p95")):
            assert {name.replace("-", " ").title(): f"{getattr(line[0][1], field):.1f}" for name, line in lines.items()
                    } == wait_by_load(pattern, percentile), (pattern, percentile)


def wait_by_load(pattern: str, percentile: str) -> dict[str, str]:
    """README 4.5's graph of every percentile for this pattern: each scheduler's wait at `percentile` ("P50", the median,
    or "P95") in the standard set-up (3 elevators, 300 passengers), as its point's label states it."""
    chart = (ROOT / "docs" / "figures" / f"wait-by-load-{pattern.lower()}.svg").read_text(encoding="utf-8")
    return dict(re.findall(rf'aria-label="([\w ]+), 3 elevators, 300 passengers: mean per-run {percentile} wait ([\d.]+)"', chart))


def section_4_1_table() -> dict[tuple[str, str], dict[str, str]]:
    """README 4.1's three tables: (pattern, scheduler) → each figure under its column's heading."""
    return {(pattern, name): dict(zip(headings[1:], figures))
            for pattern, (headings, *rows) in pattern_tables(readme_part("### 4.1 The three schedulers compared")).items()
            for name, *figures in rows}


@pytest.mark.slow
def test_the_comparison_in_4_1_matches_a_fresh_run_of_its_command():
    readme = readme_part("### 4.1 The three schedulers compared")
    assert "`python3 -m elevator compare --seeds 10`" in readme
    fresh, tests = {}, {}  # (pattern, scheduler): every figure the command prints for it, in the table's order
    for block in command_output("compare", "--seeds", "10").split("Traffic: ")[1:]:
        pattern = block.split(",")[0].capitalize()
        for name, *figures in re.findall(r"^([a-z-]+)" + r"\s+([\d.]+)" * 5 + r"\s+([\d.]+x)\s+(\d+ of \d+)$", block, re.M):
            fresh[pattern, name.replace("-", " ").title()] = figures
        for other, gap, low, high, t, p in re.findall(
                r"^Paired t-test, lowest-added-time against ([a-z-]+): average total ([\d.]+) shorter per run, 95% confidence "
                r"interval ([\d.]+) to ([\d.]+), t = ([\d.]+) with 9 degrees of freedom, p (< 0\.001|= [\d.]+)$", block, re.M):
            tests[f"{other.replace('-', ' ').title()}, {pattern.lower()}"] = [f"{gap} shorter", f"{low} to {high}", t,
                                                                      "below 0.001" if p == "< 0.001" else p[2:]]
    stated = {key: list(figures.values()) for key, figures in section_4_1_table().items()}
    assert len(stated) == 9 and stated == fresh, "README 4.1 no longer matches `compare --seeds 10`: copy the new table"
    # #155: the paired t-test table under the trust table, and what its bullets say about it
    statistics = readme_as_read("docs/statistics.md")  # #196: the t-test moved there, one line left in 4.1
    rows = [line.strip("| ").split(" | ") for line in statistics.splitlines() if re.match(r"\| (Nearest Car|Round Robin), ", line)]
    assert len(tests) == 6 and {row[0]: row[1:] for row in rows} == tests, "docs/statistics.md's t-tests no longer match the command"
    assert all(test[3] == "below 0.001" for test in tests.values()) and "In all six comparisons (against Nearest Car and against Round Robin, in each of the three patterns), p is below 0.001." in readme
    lows, ts = [float(test[1].split()[0]) for test in tests.values()], [float(test[2]) for test in tests.values()]
    assert f"Even the lowest end of every range is above {int(min(lows))} time steps" in statistics
    assert f"t is {int(min(ts))} to {int(max(ts))}, far beyond 2.26, the line for p = 0.05" in statistics
    from elevator_tools.comparison import critical_t, two_sided_p
    assert f"{critical_t(9):.2f}" == "2.26" and 6 * two_sided_p(min(ts), 9) < 0.001  # "multiplies each p by 6, and every p is still below 0.001"


@pytest.mark.slow
def test_the_t_test_worked_through_on_the_statistics_page_is_its_rows_own_calculation():
    # Fred, 2026-12-13 (#159): "explain a bit better and with some calculations what the t stat and p values mean". The
    # row whose range starts lowest, Nearest Car in the evening, re-run on its 10 traffics and worked through step by step.
    import math
    import statistics

    from elevator.schedulers import scheduler_named
    from elevator.simulation import Config, simulate
    from elevator.traffic import generate
    from elevator_tools.cli import TRAFFIC_DEFAULTS
    from elevator_tools.comparison import critical_t, two_sided_p
    from elevator_tools.reports import SCHEDULER_NAMES

    readme = readme_as_read("docs/statistics.md")  # #196: worked through on its own page
    config, totals = Config(), {"lowest-added-time": [], "nearest-car": []}
    for seed in range(1, 11):
        rows = generate("evening", TRAFFIC_DEFAULTS["passengers"], config.floors, TRAFFIC_DEFAULTS["duration"], seed)
        for name, values in totals.items():
            values.append(simulate(rows, config, scheduler_named(name)).summary.total_average)
    gaps = [near - low for low, near in zip(totals["lowest-added-time"], totals["nearest-car"])]
    for label, figures in (*((SCHEDULER_NAMES[name], values) for name, values in totals.items()), ("Gap", gaps)):
        assert f"| {label} | {' | '.join(f'{f:.2f}' for f in figures)} |" in readme, label
    mean, sd = statistics.fmean(gaps), statistics.stdev(gaps)
    error, cut = sd / math.sqrt(10), critical_t(9)
    t, p = mean / error, two_sided_p(mean / error, 9)
    # Each step written to 4 decimals, and each step's sum done on the written figures gives the written result.
    m4, sd4, root4, e4, cut4, margin4 = (round(x, 4) for x in (mean, sd, math.sqrt(10), error, cut, cut * error))
    assert round(sd4 / root4, 4) == e4 and round(m4 / e4, 2) == round(t, 2) and round(cut4 * e4, 4) == margin4
    assert (round(m4 - margin4, 2), round(m4 + margin4, 2)) == (round(mean - cut * error, 2), round(mean + cut * error, 2))
    assert f"add up to {sum(gaps):.3f} (before each is rounded); divided by 10, that is **{m4:.4f}** time steps" in readme
    assert f"Their standard deviation, the usual measure of how far gaps sit from their average, is **{sd4:.4f}** time steps" in readme
    assert f"{sd4:.4f} ÷ √10 = {sd4:.4f} ÷ {root4:.4f} = **{e4:.4f}**" in readme
    assert f"{m4:.4f} ÷ {e4:.4f} = **{t:.2f}**" in readme
    assert (f"{m4:.4f} ± {cut4:.4f} × {e4:.4f} = {m4:.4f} ± {margin4:.4f}, so **{mean - cut * error:.2f} to "
            f"{mean + cut * error:.2f}**") in readme
    assert f"p = **{p:.7f}**, about 1 chance in {round(1 / p, -5):,.0f}" in readme
    assert f"At t = {cut:.2f}, p would be {two_sided_p(cut, 9):.2f}, 1 chance in {round(1 / two_sided_p(cut, 9))}" in readme
    assert f"They run from {min(gaps):.2f} to {max(gaps):.2f}" in readme and f"The gap is {int(t)} times" in readme
    assert "(9 degrees of freedom: 10 − 1)" in readme and "the row whose range starts lowest. Each of the 10 runs" in readme
    lows = {row: float(cells[1].split()[0]) for row, *cells in (line.strip("| ").split(" | ") for line in readme.splitlines()
            if re.match(r"\| (Nearest Car|Round Robin), ", line))}
    assert min(lows, key=lows.get) == "Nearest Car, evening" and lows["Nearest Car, evening"] == round(mean - cut * error, 2)


def test_the_two_bell_curves_on_the_statistics_page_draw_the_worked_rows_own_figures():
    # Fred, 2026-12-14 (#163): "Could you simplify and add a bell curve graph maybe that helps understanding? What is the
    # 1.96 you refer to?" Each picture's description is its title, and, read off its own axis, every curve, cut-off and
    # shaded part is where the calculation puts it; t and the standard error are steps 3 and 4's, which the run checks.
    import xml.etree.ElementTree as ET
    from html import unescape
    from statistics import NormalDist

    from elevator_tools.comparison import critical_t, two_sided_p

    readme, svg = readme_as_read("docs/statistics.md"), "{http://www.w3.org/2000/svg}"
    error = float(re.search(r"÷ √10 = [\d.]+ ÷ [\d.]+ = \*\*([\d.]+)\*\*", readme).group(1))
    t = float(re.search(r"t\*\* is the average gap counted in standard errors: [\d.]+ ÷ [\d.]+ = \*\*([\d.]+)\*\*", readme).group(1))
    cut, normal = critical_t(9), NormalDist().inv_cdf(0.975)
    t_curve = lambda x: (1 + x * x / 9) ** -5  # Student's t for 9 degrees of freedom, up to a constant
    teal, gold, grey, white = "#4fd1c5", "#f6c35b", "#9aa6b8", "#dde3ee"

    def read(name: str, right: str, labels: tuple[str, ...]) -> dict:
        picture = (ROOT / "docs" / "figures" / f"{name}.svg").read_text(encoding="utf-8")
        title = unescape(re.search(r"<title>(.*?)</title>", picture).group(1))
        assert f"![{title}](figures/{name}.svg)" in readme, name
        root = ET.fromstring(picture)
        assert all(label in "".join(root.itertext()) for label in labels), name
        ticks = {e.text: float(e.get("x")) for e in root.iter(f"{svg}text")}
        scale = lambda x: -4 + (x - ticks["−4"]) * (int(right) + 4) / (ticks[right] - ticks["−4"])
        base = next(float(e.get("y1")) for e in root.iter(f"{svg}line") if e.get("y1") == e.get("y2"))
        lines = [e for e in root.iter(f"{svg}line") if e.get("x1") == e.get("x2") and e.get("stroke") != "#5b6577"]
        points = lambda e: [tuple(map(float, xy.split(","))) for xy in e.get("points").split()]
        return {"cuts": {(e.get("stroke"), round(scale(float(e.get("x1"))), 2)) for e in lines},
                "curves": {e.get("stroke"): [(scale(x), base - y) for x, y in points(e)] for e in root.iter(f"{svg}polyline")},
                "shaded": [sorted({round(scale(x), 2) for x, _ in points(e)}) for e in root.iter(f"{svg}polygon")]}

    def follows(curve: list, shape) -> bool:  # each point's height against the middle's, as the curve's own shape has it
        top = max(h for _, h in curve)
        return all(abs(h / top - shape(x) / shape(0)) < 0.01 for x, h in curve)

    first = read("bell-curve", "+4", (f"{cut:.2f}", f"{normal:.2f}", f"{error:.4f}", f"{cut * error:.2f} time steps"))
    assert first["cuts"] == {(gold, -round(cut, 2)), (gold, round(cut, 2)), (grey, -round(normal, 2)), (grey, round(normal, 2))}
    assert follows(first["curves"][teal], t_curve) and follows(first["curves"][grey], NormalDist().pdf)
    assert [(s[0], s[-1]) for s in first["shaded"]] == [(-round(cut, 2), round(cut, 2))]
    second = read("bell-curve-p", "+12", (f"{cut:.2f}", f"{t:.2f}", f"{two_sided_p(t, 9):.7f}", "5 in 100"))
    assert second["cuts"] == {(gold, -round(cut, 2)), (gold, round(cut, 2)), (white, t)}
    assert list(second["curves"]) == [teal] and follows(second["curves"][teal], t_curve)
    assert [(s[0], s[-1]) for s in second["shaded"]] == [(-4.5, -round(cut, 2)), (round(cut, 2), 12.5)]
    assert f"{normal:.2f}" == "1.96" and f"with 50 runs it is {critical_t(49):.2f}" in readme
    assert f"95 in 100 land within {cut:.4f} of the middle" in readme
    assert f"95 in 100 land within {normal:.2f} of its middle" in readme


def images(text: str) -> list[str]:
    """The pictures a README part shows, as their paths."""
    return re.findall(r"!\[[^\]]+\]\((docs/figures/[\w.-]+)\)", text)


def experiment_tables(output: str) -> dict[str, list[list[tuple[str, ...]]]]:
    """Each traffic pattern's tables in an `experiment` command's output: a list of rows of figures per table."""
    tables = {}
    for block in output.split("Traffic: ")[1:]:
        pattern = block.split(",")[0].capitalize()
        tables[pattern] = [re.findall(r"^(\d+)\s+([\d.]+)\s+([\d.]+)(?:\s+([\d.]+))?$", table, re.M)
                           for table in re.split(r"^[A-Z0-9][^\n]*:\n", block, flags=re.M)[1:]]
    return {pattern: [[tuple(f for f in row if f) for row in table] for table in pair] for pattern, pair in tables.items()}


@pytest.mark.slow
def test_the_elevators_figures_in_4_5_match_a_fresh_run_of_their_command():
    # Fred, #165: a graph in place of the three tables; the figures the text keeps are re-run. 5.5 also backs the result
    # at the top: 3 elevators under Lowest Added Time against 6 under Nearest Car, in the morning.
    part = readme_part("### 4.5 Elevators needed and the breaking point")
    assert "`python3 -m elevator experiment elevators`" in part and "\n|" not in part
    section = part[part.index("**Fewer or more elevators, the same 300 passengers.**"):]
    assert images(section) == ["docs/figures/elevators-needed.svg"]
    fresh = experiment_tables(command_output("experiment", "elevators"))  # per pattern: average total, 95th percentile, worst wait
    totals = {pattern: tables[0] for pattern, tables in fresh.items()}  # rows: elevators, then each scheduler's figure
    one = [totals[pattern][0][1] for pattern in ("Morning", "Evening", "Lunchtime")]
    assert all(len(set(totals[pattern][0][1:])) == 1 for pattern in totals)  # "every scheduler gives the same result"
    assert (f"an average total of {one[0]} time steps in morning traffic, {one[1]} in evening and {one[2]} at lunchtime") in section
    assert f"(morning: {', '.join(row[1] for row in totals['Morning'][2:])})" in section
    assert f"at lunchtime it takes 6 ({totals['Lunchtime'][5][2]})" in section
    for pattern, rows in totals.items():  # 3 under Lowest Added Time beat 4 under Nearest Car and 6 under Round Robin
        assert float(rows[2][1]) < float(rows[3][2]) and float(rows[2][1]) < float(rows[5][3]), pattern
    evening, lunchtime = totals["Evening"], totals["Lunchtime"]
    assert float(evening[3][2]) > float(evening[2][1]) > float(evening[4][2])  # Nearest Car with 5 overtakes it
    assert float(lunchtime[4][2]) > float(lunchtime[2][1]) > float(lunchtime[5][2])  # at lunchtime it takes 6
    three, six = ([table[count - 1][column] for table in fresh["Morning"]] for count, column in ((3, 1), (6, 2)))
    assert (f"({three[0]} against {six[0]}), and their long waits are shorter (95th percentile wait {three[1]} against {six[1]}, "
            f"worst wait {three[2]} against {six[2]})") in part


@pytest.mark.slow
def test_the_table_in_4_4_matches_a_fresh_run_of_its_command():
    part = readme_part("### 4.4 Express elevators and a sky lobby")
    assert "`python3 -m elevator experiment sky-lobby`" in part
    fresh = experiment_tables(command_output("experiment", "sky-lobby"))
    expected = [(pattern, totals[0], totals[1], totals[2], waits[1], waits[2], worst[1], worst[2])
                for pattern, (total_table, wait_table, worst_table) in fresh.items()
                for totals, waits, worst in zip(total_table, wait_table, worst_table)]
    stated = re.findall(r"^\| (Morning|Evening|Lunchtime) \| (\d+)" + r" \| ([\d.]+)" * 6 + r" \|$", part, re.M)
    assert len(expected) == 6 and stated == expected, "README 4.4's table no longer matches `experiment sky-lobby`"


def test_4_4s_answer_line_gives_the_range_its_table_shows():
    # #246: "about a third" stood for 33 to 38%; the line now gives each range, worked out from the table's average totals.
    part = readme_part("### 4.4 Express elevators and a sky lobby")
    rows = re.findall(r"^\| (?:Morning|Evening|Lunchtime) \| (\d+) \| ([\d.]+) \| ([\d.]+) \|", part, re.M)
    slower = {elevators: sorted(round(100 * (float(with_) / float(without) - 1)) for row_elevators, without, with_ in rows
                                if row_elevators == elevators)
              for elevators in ("3", "6")}
    three, six = (f"{slower[elevators][0]}–{slower[elevators][-1]}%" for elevators in ("3", "6"))
    assert len(rows) == 6
    assert f"a sky lobby is slower in every pattern: {three} slower with 3 elevators, {six} with 6." in part


@pytest.mark.slow
def test_the_table_in_4_2_matches_fresh_runs_of_its_commands():
    # Fred, 2026-12-13 (#147): the standard building's lead, beside three other buildings, each from `compare --seeds 10`.
    part = readme_part("### 4.2 In other buildings")
    buildings = {"The standard one: 60 floors, 3 elevators, 300 passengers": (),
                 "60 floors, 3 elevators, **450 passengers**": ("--passengers", "450"),
                 "**20 floors, 4 elevators**, 300 passengers": ("--floors", "20", "--elevators", "4"),
                 "**10 floors, 2 elevators**, 300 passengers": ("--floors", "10", "--elevators", "2")}
    assert all(" ".join(options) in part for options in buildings.values())
    stated = {row[0]: row[1:] for row in (line.strip("| ").split(" | ") for line in part.splitlines() if line.startswith("| ") and "against" in line)}
    for building, options in buildings.items():
        averages = {}
        for block in command_output("compare", "--seeds", "10", *options).split("Traffic: ")[1:]:
            for name, average in re.findall(r"^(lowest-added-time|nearest-car)" + r"\s+[\d.]+" * 2 + r"\s+([\d.]+)", block, re.M):
                averages[block.split(",")[0], name] = float(average)
        cells = []
        for pattern in ("morning", "evening", "lunchtime"):
            ours, theirs = averages[pattern, "lowest-added-time"], averages[pattern, "nearest-car"]
            shorter = 100 * (1 - ours / theirs)
            cells.append(f"{ours:.2f} against {theirs:.2f} ({shorter:.0f}%)" if abs(shorter) >= 1 else f"{ours:.2f} against {theirs:.2f} ({shorter:.1f}%)".replace("-", "−"))
        assert stated[building] == cells, building


def test_every_check_on_the_checks_page_links_to_the_first_line_of_its_test():
    part = (ROOT / "docs" / "checks.md").read_text(encoding="utf-8")  # #196: section 3's tables moved there
    assert not re.search(r"\]\(\.\./tests/test_\w+\.py#L\d+\)", part), "a link to a test's line without the test's name as hover text"
    links = re.findall(r'\[([^\]]*)\]\(\.\./(tests/test_\w+\.py)#L(\d+) "(test_\w+)"\)', part)  # [x](../tests/x.py#L12 "test_name")
    assert len(set(links)) >= 12, "docs/checks.md links each check to the test that makes it"
    for text, path, line, name in links:
        # Fred, 2026-12-12 (#135): the Test column reads `file.py` › the test's name with its underscores as spaces
        readable = re.sub(r"(\d)_(\d)", r"\1.\2", name.removeprefix("test_")).replace("_", " ")
        for scheduler in SCHEDULER_NAMES:  # #157: a scheduler's name capitalised, in a test's name too
            readable = re.sub(scheduler, scheduler, readable, flags=re.I)
        assert text == f"`{path.removeprefix('tests/')}` › {readable}", f"{text!r} should name {path} and {name}"
        lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
        found = [i for i, source in enumerate(lines, 1) if source.startswith(f"def {name}(")]
        # A test added above shifts every link below it (three times on #135): name the line to copy.
        assert found == [int(line)], f"{path}#L{line} should be #L{found[0]}, the first line of {name}: run python scripts/repoint_test_links.py" if found else f"{path} has no {name}"


@pytest.mark.slow
def test_round_robin_and_nearest_car_fail_the_crowd_test_as_many_times_as_checks_5_1_says():
    round_robin, nearest_car = len(failures("round-robin")), len(failures("nearest-car"))
    row = next(line for line in (ROOT / "docs" / "checks.md").read_text(encoding="utf-8").splitlines() if line.startswith("| **Every passenger is served eventually**"))
    row = links_as_their_text(row)
    assert f"in all {BUILDINGS} buildings; Round Robin fails it in {round_robin}, Nearest Car in {nearest_car} " in row
    assert f"The crowd test: in {BUILDINGS} made-up buildings" in row
    assert f"made to last {CROWD_UNTIL[1] // CROWD_UNTIL[0]} times longer" in row


def test_section_5_states_the_random_runs_as_the_always_true_checks_make_them():
    part = readme_as_read("docs/checks.md")
    sizes = f"{MOST_ELEVATORS} elevators, {MOST_FLOORS} floors"
    assert f"one of {RANDOM_BUILDINGS} small buildings the computer makes up (up to {sizes} and {MOST_PASSENGERS} passengers)" in part
    assert f"The computer makes up {RANDOM_BUILDINGS} small buildings at random" in part
    assert part.count(f"more than {sizes} or {MOST_PASSENGERS} passengers") == 2  # 5.4 and 5.5


METHOD_PICTURE = (  # Fred, 2026-12-12 (#135): the four steps with one example each, and the arrow back; approved word for word
    # (#196: its section numbers follow the moves: the tables to docs/checks.md 5.1-5.5, the comparison to 4.1)
    "How the results are checked, in four steps. 1. Set the criteria: the brief's rules, which must hold in every run; "
    "the brief's measure, total time per passenger; my own criteria (5.1, 5.2, 5.3). For example, no elevator carries more "
    "than its capacity. 2. Check each one: tests for the brief's rules and my own criteria; GitHub runs every test on every "
    "push (5.1, 5.2, 5.3, 5.4). For example, capacity is checked after every stop. 3. Compare with simpler schedulers: Lowest "
    "Added Time against Nearest Car and Round Robin, on the same requests (4.1). For example, the same morning, run by all "
    "three. 4. Say what is not checked: the gaps and known limits, written down (5.5). For example, no real building's "
    "traffic. A dashed arrow goes from step 4 back to step 1: a gap found becomes a new criterion; Jenny's case gave “no "
    "overbooking” (5.3).")


def test_section_5_opens_with_the_four_steps_and_their_picture():
    part = readme_part("## 5. How the results are checked")
    seen = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", part)  # each link to a heading as the words a reader sees
    steps = {step: re.findall(r"\(([\d., ]+)\)", rest) for step, rest in re.findall(r"^\d\. \*\*([^*]+)\*\*: (.*)$", seen, re.M)}
    assert steps == {"Set the criteria": ["5.1", "5.2", "5.3"], "Check each one": ["5.1, 5.2, 5.3, 5.4"],
                     "Compare with simpler schedulers": ["4.1"], "Say what is not checked": ["5.5", "1.3", "5.3"]}
    # Fred, 2026-12-16 (#196): "Delete the sentence" about AI evaluation guides
    assert "The results are checked in four steps.\n" in part and "evaluation guides" not in part
    assert f"![{METHOD_PICTURE}](docs/figures/how-results-are-checked.svg)" in part
    picture = (ROOT / "docs" / "figures" / "how-results-are-checked.svg").read_text(encoding="utf-8")
    assert f"<title>{METHOD_PICTURE}</title>" in picture.replace("&#39;", "'")
    # Each box: its heading, its subsections, and its example, as the description says.
    for line in ["1. Set the criteria", "2. Check each one", "3. Compare with", "simpler schedulers", "4. Say what is",
                 "not checked", "5.1 · 5.2 · 5.3", "5.1 · 5.2 · 5.3 · 5.4", "4.1", "5.5", "For example: no elevator",
                 "carries more than its capacity", "For example: capacity is", "checked after every stop",
                 "For example: the same", "morning, run by all three", "For example: no real", "building's traffic",
                 "A gap found becomes a new criterion: Jenny's case gave “no overbooking” (5.3)"]:
        assert f">{line}</text>" in picture, line
    # Its look (F15): teal headings, gold subsections, italic examples, three arrows forward and a dashed one back.
    assert len(re.findall(r'fill="#4fd1c5" font-weight="700">\d\. ', picture)) == 4
    assert len(re.findall(r'fill="#f6c35b" font-weight="600">\d\.', picture)) == 4
    assert len(re.findall(r'font-style="italic">For example: ', picture)) == 4
    assert picture.count('marker-end="url(#arrow)"') == 4 and picture.count('stroke-dasharray') == 1


def test_sections_5_1_to_5_3_share_one_table_shape():
    # Fred, 2026-12-12 (#135): one table, the test in its own column, explained once (#196: on docs/checks.md).
    part = readme_as_read("docs/checks.md")
    assert ("5.1, 5.2 and 5.3 use one table: the criterion, how it is checked, the test that checks it (the link opens the "
            "test in the code), and the result: ✅ holds, ⚠️ partly, ❌ not done.") in part
    for heading in ["## 5.1 The brief's rules: they must hold in every run", "## 5.2 The brief's measure: total time per passenger",
                    "## 5.3 My own criteria"]:
        rows = [line for line in readme_part(heading, page="docs/checks.md").splitlines() if line.startswith("|")]
        assert rows[0] == "| Criterion | How it is checked | Test | Result |", heading
        assert all(row.count(" | ") == 3 for row in rows[2:]), f"{heading}: every row has its four cells"


def test_section_5_2_points_to_4_1_and_lists_the_checks_that_keep_the_comparison_fair():
    # Fred, 2026-12-13 (#144): how far to trust the comparison is "analysis iof the statistical significance of the
    # resutls", not a test: it lives in 5.1, and 3.2 keeps only the checks that pass or fail.
    part = links_as_their_text(readme_part("## 5.2 The brief's measure: total time per passenger", page="docs/checks.md"))
    assert ("The brief's measure is compared, not passed or failed: Lowest Added Time against Nearest Car and Round Robin, "
            "and how far to trust that comparison, are in 4.1. The tests here check only that the comparison is fair and that its figures are right.") in part
    rows = [line.split(" | ") for line in part.splitlines() if line.startswith("| **")]
    assert [row[0].strip("|* ") for row in rows] == ["Every scheduler gets the same passengers",
                                                      "The percentiles, the slowest passengers and the best possible total are worked out right"]
    assert [row[3].strip("| ") for row in rows] == ["✅"] * 2
    assert "summary has the best possible average total time" in rows[1][2]


def test_section_4_1_ends_with_how_far_to_trust_it_each_row_a_question_answered_in_words():
    # Fred, 2026-12-13 (#140): "why is their a check mark in Result?" The measure is compared, not passed: each row is a
    # question, answered in words, and every figure it quotes is the table's above it (#144 moved it here from 3.2).
    section, lead = readme_part("### 4.1 The three schedulers compared"), "**How far to trust this comparison.** Each row is a question to ask before trusting it.\n"
    assert lead in section
    part = links_as_their_text(section.split(lead)[1])
    table = section_4_1_table()
    patterns, (lowest_added_time, *others) = ("Morning", "Evening", "Lunchtime"), ("Lowest Added Time", "Nearest Car", "Round Robin")

    def figure(pattern: str, scheduler: str, column: str) -> float:
        return float(table[pattern, scheduler][column].rstrip("x"))

    worst = [figure("Morning", name, "Worst wait") for name in (lowest_added_time, *others)]  # #147: one measure for the slowest
    assert f"Morning, worst wait: {worst[0]:.1f} time steps, against {worst[1]:.1f} for Nearest Car and {worst[2]:.1f}" in part
    assert "Yes: the lowest average total time in the morning, evening and lunchtime." in part and all(
        figure(pattern, lowest_added_time, "Avg total") < figure(pattern, other, "Avg total") for pattern in patterns for other in others)
    won, run = zip(*(map(int, table[pattern, lowest_added_time]["Best in"].split(" of ")) for pattern in patterns))
    assert won == run and f"fastest in all {sum(run)} runs, and in all 150; with 50 runs per pattern" in part
    # Fred, 2026-12-13 (#147): 150 wins on the same passengers is not chance, put as a coin landing heads 150 times
    assert "Yes. Lowest Added Time beats Nearest Car and Round Robin in all 150 runs, each on the same passengers" in part
    assert "like a coin landing heads 150 times in a row." in part
    vs_best = sorted(figure(pattern, lowest_added_time, "vs best") for pattern in patterns)
    assert f"about twice that ({vs_best[0]:.2f}x to {vs_best[-1]:.2f}x)" in part
    lines = part.strip().split("\n\n")[0].splitlines()  # the questions table; the t-test table follows it (#155)
    assert lines[0] == "| Question | How it is checked | Answer |"
    rows = [line.split(" | ") for line in lines[2:]]
    assert [row[0].strip("|* ") for row in rows] == [
        "Is it better than simpler schedulers?", "Could it be the luck of one run?", "Can anyone get the same numbers?",
        "Does it help the slowest passengers too, not only the average?",
        "Is the difference bigger than chance?", "Does it hold on a real building's traffic?", "How close is it to the best possible?"]
    assert all(re.match(r"(Yes|Unlikely|Partly|No|Not known)\b", row[2]) for row in rows) and not re.search("[✅⚠❌]", part)


def test_section_5_5_says_what_is_not_checked_with_the_tests_own_sizes():
    # Fred, 2026-12-13 (#150): each gap in plain words: what is not checked, an example, and why it matters.
    part = readme_part("## 5.5 What is not checked", page="docs/checks.md")
    assert re.findall(r"^- \*\*([^*]+)\*\*:", part, re.M) == [
        "That everyone is served eventually, in every building", "The rules in bigger buildings", "Real traffic",
        "How close to the best possible schedule", "How a page looks"]
    assert (f"the crowd test makes up {BUILDINGS} such buildings, and under Lowest Added Time that passenger's wait does not grow "
            f"when the crowd lasts {CROWD_UNTIL[1] // CROWD_UNTIL[0]} times longer, in all of them") in part
    assert f"covers only the random buildings, kept small so that all {RANDOM_BUILDINGS} run in seconds" in part
    assert "such as the 60 floors and 300 passengers of the README's Results" in part and (
        "a 60-floor building, 3 elevators of capacity 10, 300 passengers over 1,800 time steps" in readme_part("## 4. Results"))


def test_the_readme_and_its_pages_use_bold_not_colour():
    # Fred, 2026-12-16 (#196): "Bold instead of colour": orange text on GitHub's white page is about 2:1 against the usual
    # 4.5:1, and outside GitHub's page the colour shows as formula code. The facts and their figures stay, in bold.
    for page in PAGES:
        written = (ROOT / page).read_text(encoding="utf-8")
        assert "$`" not in written and "\\color{" not in written, page
    results = readme_part("## 4. Results", raw=True)
    assert "**In colour:**" not in results and "<details>" not in results and "<table>" not in results
    assert "| Lowest Added Time | 26.74 | **31.96** |" in results  # 4.1's morning ride, a figure that shows its fact
    assert "A colour per fact" not in (ROOT / "CODING_STANDARDS.md").read_text(encoding="utf-8")


def test_the_result_at_the_top_is_4_1s_tables_own_figures():
    # Independent review, 16 Dec (#196): the top said it was re-run by the tests and was not; and the result in real times.
    table = section_4_1_table()
    patterns = ("Morning", "Evening", "Lunchtime")
    def spread(name: str, column: str) -> list[float]:
        return sorted(float(table[pattern, name][column]) for pattern in patterns)
    lowest, nearest, robin = (spread(name, "Avg wait") for name in SCHEDULER_NAMES)
    shorter = sorted(100 * (1 - float(table[p, "Lowest Added Time"]["Avg total"]) / float(table[p, "Nearest Car"]["Avg total"])) for p in patterns)
    assert all(table[p, "Lowest Added Time"]["Best in"] == "10 of 10" for p in patterns)
    top = readme_as_read().split("\n**Watch it run:**")[0]
    assert (f"Lowest Added Time's average wait was {lowest[0]:.0f} to {lowest[-1]:.0f} time steps, against {nearest[0]:.0f} to "
            f"{nearest[-1]:.0f} under Nearest Car and about {robin[1]:.0f} under Round Robin, and its average total time, wait "
            f"plus travel, {shorter[0]:.0f}–{shorter[-1]:.0f}% shorter than Nearest Car's. It had the shortest average total in "
            f"every one of the {10 * len(patterns)} runs") in top
    assert max(robin) - min(robin) < 1  # "about 55"


SCHEDULER_NAMES = ("Lowest Added Time", "Nearest Car", "Round Robin")  # Fred, 2026-12-13 (#157): always capitalised


def test_the_scheduler_names_are_capitalised_everywhere():
    """In every file of the project, each scheduler's name in words starts each word with a capital; the command-line
    values (lowest-added-time) are not names in words."""
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    names = re.compile("|".join(name.replace(" ", r"\s+") for name in SCHEDULER_NAMES), re.I)
    lower = [
        f"{path}: {match[0]!r}"
        for path in tracked
        if path.endswith((".md", ".py", ".html", ".svg", ".js", ".css", ".toml", ".yml"))
        for match in names.finditer((ROOT / path).read_text(encoding="utf-8"))
        if " ".join(match[0].split()) not in SCHEDULER_NAMES
    ]
    assert lower == [], f"{len(lower)} scheduler names not capitalised, first: {lower[:5]}"
