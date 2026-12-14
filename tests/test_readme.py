"""The README's figures that drift as the project grows: how many tests (in all, and of each kind in section 3's table), how many rules, the engine's size; 5.3's
fairness weight part, in order (the formula, Cara's example recalled with 2.1's picture and re-run at three weights, the
chart, the conclusion), its figures matching the chart; and
the README's order (numbered sections, the brief's checklist last), with every link inside it leading to a heading; the
examples it quotes (the replay example, the passenger passed again and again, call history's next callers' delay), re-run;
5.5's breaking point kept short, shown by its graph, its bold line's worst waits re-run, and its elevators graph with the figures the text keeps (the 1-elevator totals, where Nearest Car overtakes) re-run; the tables in 5.1 (with its paired t-tests, one row worked through step by step and re-run, and its two bell curves drawn where the calculation puts each curve, cut-off and shaded part), 5.2 and 5.4, re-run from their commands; in each part of
section 5, each fact in a colour of its own shared only by the few figures that show it, with no folded table; the scheduler
names capitalised in every file; and every
check section 3 links to, at its test's first line, named as its file and its name with spaces; section 3's four steps
and their picture, its one table shape in 3.1 to 3.3, 3.2's checks that the comparison is fair, 5.1's questions on how far to trust it, answered in words with its own figures, and 3.4's rows, sorted by what they check, each with its count and test files; 3.5's gaps, with the tests' own sizes; section 4's samples, re-run from their commands, and its picture of the code. Also: every rule a comment or doc cites is in the file it names, and every link between the Markdown files leads to a file that exists."""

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
COLOURS = ("orange", "dodgerblue", "mediumseagreen")  # a part's first fact, its second, its third (#157)
COLOUR = re.compile(r"\$`\\color\{(\w+)\}\\text\{([^`]*)\}`\$")  # $`\color{orange}\text{43\%}`$: GitHub's only colour (#155)


def readme_as_read() -> str:
    """The README with each rule link shown as its code and coloured text as its words, as a reader sees it."""
    text = RULE_LINK.sub(r"\1", (ROOT / "README.md").read_text(encoding="utf-8"))
    # A coloured "10 of 10" in a narrow column takes no-break spaces, or GitHub wraps it out of sight (#157).
    return COLOUR.sub(lambda match: match[2].replace("\\%", "%").replace("\u00a0", " "), text)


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

    # When this fails, update the README's numbers. The total test count is written once, in section 3 (beside the count
    # of each kind), so two branches that each add a test collide on two lines rather than four (retro of #89).
    assert f"{tests} tests, run by GitHub on every push and pull request." in readme
    slides = (ROOT / "site" / "slides" / "index.html").read_text(encoding="utf-8")
    assert re.findall(r"\b\d+ tests\b", readme + slides) == [f"{tests} tests"], "an \"N tests\" phrase outside section 3's total: the README and the slides state the test count only there"
    assert f"({rules} rules, each with who settled it and why)" in readme
    assert f"`elevator/` is the rules engine: {engine} lines of Python in all" in readme


SECTION_3_4_ROWS = {  # README 3.4's rows (Fred, 2026-12-13, #146: sorted by what they check): what, how it starts, test files
    ("**The rules engine**, by hand", "A few passengers;"): ("test_simulation.py", "test_sky_lobby.py"),
    ("**The rules engine**, at random", "The computer makes up"): ("test_invariants.py", "test_served_eventually.py"),
    ("**The traffic generator**", "The same seed"): ("test_traffic.py",),
    ("**What is shown**: the command line, tables, charts and animation pages", "Each shows"): (
        "test_animation_in_browser.py", "test_animation_page.py", "test_charts.py", "test_command_line.py", "test_experiments.py"),
    ("**The README, the slides and the engine's size**", "Their figures"): ("test_readme.py", "test_slides.py", "test_size.py"),
}


def test_each_row_of_section_3_4_counts_the_tests_in_its_files():
    collected = collected_tests()
    per_file = Counter(re.findall(r"^tests/(test_\w+\.py)::", collected, re.M))
    section = readme_part("### 3.4 Standard software checks")

    # Every test file is in one row, so a new file cannot go uncounted, and the rows add up to every test.
    assert sorted(f for files in SECTION_3_4_ROWS.values() for f in files) == sorted(per_file)
    assert "All the tests, sorted by what they check; each test is counted once, so the rows add up to the total above." in section
    assert "The total at the top of section 3 is the real number of tests." in section
    assert "| What is tested | How many | Test files |" in section
    assert f"The {per_file['test_animation_in_browser.py']} that play a page in Chrome" in section
    rows = [line.split(" | ") for line in section.splitlines() if line.startswith("| **")]
    assert len(rows) == len(SECTION_3_4_ROWS)
    # A short table, then each row's long text in a block of its own below it, in the same order (Fred, 2026-12-13:
    # six columns squeezed the text into many lines).
    blocks = re.findall(r"^(\*\*.+)\n\n- \*\*How:\*\* (.+)\n- \*\*For example:\*\* .+\n- \*\*What it does not prove:\*\* .+$",
                        section, re.M)
    assert len(blocks) == len(SECTION_3_4_ROWS)
    for row, block, ((what, how), files) in zip(rows, blocks, SECTION_3_4_ROWS.items()):
        names = ", ".join(f"[`{f}`](tests/{f})" for f in files)  # Fred, 2026-12-12 (#135): each row names its test files
        assert row[0].lstrip("| ") == what, what
        assert row[1:] == [str(sum(per_file[f] for f in files)), names + " |"], what
        assert block[0] == what and block[1].startswith(how), what


def test_the_fairness_weight_section_quotes_its_chart():
    section = readme_part("### 5.3 Fairness vs efficiency: the fairness weight")
    assert "(docs/figures/weight-tradeoff.svg)" in section
    assert "| Traffic | Weight |" not in section  # the chart replaced the table (Fred, 2026-12-08)
    assert "Ignoring the delay to others" not in section and "89.8" not in section  # Fred, 2026-12-14 (#169): "not very useful"
    assert "morning average total time is 68.14 time steps, against 58.69 at weight 1" in section
    # The worst wait is half of fairness (#147): weight 1's reason to stay the default.
    assert "(morning: 58.18 at weight 0.25, against 58.69), weight 1 a shorter worst wait (morning: 82.2, against 92.5 at weight 0.25; lunchtime: 98.4, against 112.2)" in section
    chart = (ROOT / "docs" / "figures" / "weight-tradeoff.svg").read_text(encoding="utf-8")
    for label in ("Morning, weight 8: average total 68.14<", "Morning, weight 1: average total 58.69<",
                  "Morning, weight 0.25: average total 58.18<", "Morning, weight 1: mean per-run worst wait 82.2<",
                  "Morning, weight 0.25: mean per-run worst wait 92.5<", "Lunchtime, weight 1: mean per-run worst wait 98.4<",
                  "Lunchtime, weight 0.25: mean per-run worst wait 112.2<"):
        assert label in chart, label


def test_the_fairness_weight_section_opens_with_the_formula_runs_caras_example_and_concludes_after_the_chart():
    # Fred, 14 Dec (#164): the weight introduced through the formula, shown whole (2.1's line, which fits GitHub's
    # page); the example is Cara's from 2.1; "Weight 1 stays the default" is "a conclusion we draw after the graphs".
    from elevator.schedulers import LowestAddedTime
    from elevator.simulation import Config, simulate

    section = readme_part("### 5.3 Fairness vs efficiency: the fairness weight")
    formula = "```text\nadded time = the new passenger's time + weight × (each other passenger's delay, added up)\n```"
    order = [section.index(formula), section.index("| Weight | E1's added time: 8 + weight × 4 | E2's added time: 10 + weight × 0 | Cara gets |"),
             section.index("(docs/figures/weight-tradeoff.svg)"), section.index("**Weight 1 stays the default:")]
    assert order == sorted(order), "formula, then Cara's table, then the chart, then the conclusion"
    for line in ("| 0 | 8 + 0 × 4 = 8 | 10 | E1 |", "| 0.25 | 8 + 0.25 × 4 = 9 | 10 | E1 |", "| 1 (default) | 8 + 1 × 4 = 12 | 10 | E2 |"):
        assert line in section, line
    assert "At weight 0, Cara arrives at step 12 and Anna and Ben at step 17. At weight 1, Cara arrives at step 14 and Anna and Ben at step 15." in section
    # Fred, 2026-12-14 (#169): "What does the 8 refer to?"; and Cara's example "back in this section as well", 2.1's picture.
    assert ("The weight says how much one time step of delay to someone else counts, against one time step of the new "
            "passenger's own time: at weight 0 it counts for nothing, at 1 (the default) the same, and at 8 (the highest "
            "weight in the chart further down) eight times as much.") in section
    recap = ("Cara's example from [2.1](#21-lowest-added-time), recalled: Anna and Ben are riding E1 up from floor 1 to floor 13 "
             "when, at step 4, Cara calls from floor 6, going to floor 9. The scheduler tries her in each elevator:")
    picture = re.search(r"!\[Cara's example as a tree\.[^]]*\]\(docs/figures/cara-tries\.svg\)", section)
    assert picture and picture[0] in readme_part("### 2.1 Lowest Added Time"), "5.3 shows 2.1's picture, as 2.1 does"
    assert section.index(formula) < section.index(recap) < picture.start() < order[1]

    cara = [(1, "Anna", 1, 13), (1, "Ben", 1, 13), (4, "Cara", 6, 9)]
    def run(weight, requests=cara):
        return simulate(requests, Config(elevators=2), LowestAddedTime(weight=weight)).passengers
    assert {p.arrived for p in run(1, cara[:2]).values()} == {15}  # Anna and Ben with nobody else
    runs = {w: run(w) for w in (0, 0.25, 1)}
    # Own time counted from her call (step 4), as in 2.1; in E1 she delays Anna and Ben 2 steps each: 4 in all.
    assert {w: (r["Cara"].elevator, r["Cara"].total, r["Cara"].arrived, r["Anna"].arrived, r["Ben"].arrived)
            for w, r in runs.items()} == {0: ("E1", 8, 12, 17, 17), 0.25: ("E1", 8, 12, 17, 17), 1: ("E2", 10, 14, 15, 15)}


def test_the_readme_is_numbered_with_the_brief_last():
    # Owner, 2026-12-09 (#79): numbered sections, the Bonus parts inside Results, the brief's checklist at the very bottom.
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert re.findall(r"^## (.+)$", readme, re.M) == [
        "1. Assumptions, simplifications and trade-offs", "2. How it works", "3. How the results are checked",
        "4. How to run it", "5. Results", "6. Time spent", "7. Next steps",
        "8. What the brief asked, and where it's answered"]
    results = readme.split("\n## 5. Results\n")[1].split("\n## ")[0]
    assert re.findall(r"^### (.+)$", results, re.M) == [
        "5.1 The three schedulers compared", "5.2 In other buildings", "5.3 Fairness vs efficiency: the fairness weight",
        "5.4 Express elevators and a sky lobby", "5.5 Elevators needed and the breaking point", "5.6 With call history",
        "5.7 Known limits"]  # Fred, 2026-12-13 (#147): the brief's measure, the brief's bonuses, then my own questions
    checks = readme.split("\n## 3. How the results are checked\n")[1].split("\n## ")[0]
    assert re.findall(r"^### (.+)$", checks, re.M) == [  # Fred, 2026-12-12 (#130): sorted by criterion
        "3.1 The brief's rules: they must hold in every run", "3.2 The brief's measure: total time per passenger",
        "3.3 My own criteria", "3.4 Standard software checks", "3.5 What is not checked"]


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
    # #169 review: they call at step 1 and board at step 2, so 2.1 says they "call … and get E1", not "get into E1" at step 1.
    assert "At step 1, Anna and Ben call from floor 1, both going to floor 13, and get E1." in readme_part("### 2.1 Lowest Added Time")
    assert (lowest["Anna"].boarded, lowest["Ben"].boarded) == (2, 2)
    assert {p: (r.elevator, r.arrived, r.total) for p, r in lowest.items()} == {
        "Anna": ("E1", 15, 14), "Ben": ("E1", 15, 14), "Cara": ("E2", 14, 10)}
    assert {p: (r.elevator, r.arrived, r.total) for p, r in nearest.items()} == {
        "Anna": ("E1", 17, 16), "Ben": ("E1", 17, 16), "Cara": ("E1", 12, 8)}


def test_the_passed_over_example_is_the_example_file_and_holds_under_round_robin_weight_0_and_one_elevator_only():
    # Independent review, 10 Dec (#99): nothing bounded her wait. #110: Lowest Added Time bounded it with 2 or more
    # elevators; #126: no overbooking (C12) bounds it at every weight; #117: the README's small example, published.
    import csv
    from elevator.schedulers import LowestAddedTime
    from elevator.simulation import Config, simulate

    def requests(until):
        groups = [(t, f"g{k}-{i}", 2, 10) for k, t in enumerate(range(0, until, 18), start=1) for i in range(1, 9)]
        return sorted(groups + [(1, "Pia", 3, 10)], key=lambda row: row[0])

    def pia_waits(scheduler, until=1000, elevators=2):
        return simulate(requests(until), Config(elevators=elevators, floors=10, capacity=4), scheduler).passengers["Pia"].wait

    with open(ROOT / "examples" / "pia-passed-over.csv", newline="") as file:
        rows = [(int(r["time"]), r["id"], int(r["source"]), int(r["dest"])) for r in csv.DictReader(file)]
    assert rows == requests(1000)
    assert (pia_waits("round-robin"), pia_waits("round-robin", until=3000)) == (1008, 3006)
    assert (pia_waits("lowest-added-time"), pia_waits("lowest-added-time", until=3000)) == (21, 21)
    assert (pia_waits(LowestAddedTime(weight=0)), pia_waits(LowestAddedTime(weight=0), until=3000)) == (21, 21)
    # One elevator, with groups of 4 so it keeps up (8 every 18 steps would be too many for anyone): every scheduler gives
    # it every call, nobody else waits more than 2, and Pia's wait grows with the run: no other elevator to send them to.
    for name in ("round-robin", "nearest-car", "lowest-added-time"):
        waits = []
        for until in (300, 1000):
            groups = [(t, f"g{k}-{i}", 2, 10) for k, t in enumerate(range(0, until, 18), start=1) for i in range(1, 5)]
            passengers = simulate(sorted(groups + [(1, "Pia", 3, 10)], key=lambda row: row[0]), Config(elevators=1, floors=10,
                                  capacity=4), name).passengers
            assert max(r.wait for who, r in passengers.items() if who != "Pia") <= 2
            waits.append(passengers["Pia"].wait)
        assert waits == [306, 1008], name
    readme = readme_as_read()  # #120: the example moved to 2.3, in bullets, under the brief's goal it tests
    for line in [
        "- **The building**: 2 elevators of capacity 4, 10 floors.",
        "- **The crowd**: 8 people call from floor 2 at time 0 and every 18 time steps until time 1,000, all going to floor "
        "10. 18 steps is one elevator's round trip, so whenever an elevator is back at floor 2, a new group is waiting there.",
        "- **Pia** calls from floor 3 at time 1, also going to floor 10.",
        "She waits 1,008 time steps, until the groups stop; if they went on to time 3,000, she would wait 3,006.",
        "She boards E1 at time 22, having waited 21 time steps, and still 21 if the groups go on to time 3,000.",
        "- **Where it cannot help**: with a single elevator no scheduler can help her: there is no other elevator to send "
        "newcomers to.",
        "**Someone whose elevator keeps arriving full** ([watch it]"
        "(https://freddubar.github.io/elevator-simulation/passed-over/?follow=Pia)):",
    ]:
        assert line in readme, line


def test_the_no_overbooking_example_in_section_2_3_is_what_the_run_does():
    # Fred, 12 Dec (#126): no overbooking (C12) replaces the multiplier; 2.1 shows one formula line, 2.3 the second group.
    # Pia calls at 1 after the first group filled both elevators: E1 passes her at 4. At 18 the second group calls at
    # floor 2: E1 has 3 seats left for it (Pia is assigned from floor 3), E2 has 4, so 3 go to E1 and 5 to E2; E2's 5th is
    # left behind at floor 2 at 27, and Pia boards E1 at 22.
    from elevator.simulation import Config, simulate
    result = simulate(pia_example(), Config(elevators=2, floors=10, capacity=4), "lowest-added-time")
    pia = [(e.time, e.kind, e.elevator) for e in result.events if e.passenger == "Pia"]
    assert pia[:4] == [(1, "assigned", "E1"), (4, "left_behind", "E1"), (4, "assigned", "E1"), (22, "boarded", "E1")]
    second = [e.elevator for e in result.events if e.kind == "assigned" and e.time == 18]
    assert second == ["E1"] * 3 + ["E2"] * 5
    assert [(e.time, e.kind) for e in result.events if e.passenger == "g2-8"][:2] == [(18, "assigned"), (27, "left_behind")]
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "```text\nadded time = the new passenger's time + weight × (each other passenger's delay, added up)\n```" in readme
    for line in [
        "| At time 18, the second group of 8 calls at floor 2 | E1 | E2 |",
        "| Assigned earlier, still waiting | Pia, at floor 3 | nobody |",
        "| Seats left for the group up to floor 10 | 3 | 4 |",
        "| How many of the group are sent there | 3 | 5 |",
        "The 5th sent to E2 is the one left behind at floor 2 and takes a later trip: sent to E1, they would have taken "
        "Pia's seat.",
    ]:
        assert line in readme, line


@pytest.mark.slow
def test_the_breaking_point_is_a_short_fact_shown_by_its_graph_and_its_bold_line_matches_a_fresh_run():
    # Fred, 2026-12-13 (#157): "It is an obvious fact. I jsut wanted to point it out as a fun fact"; #161: "isn't 5.5 and
    # 5.6 kind of the same things? Couldnt we combine them both?"; #165: "I think the graphs worked better here than the
    # tables. No need for too many graphs though." The bold line's worst waits at 600 passengers, from `experiment load`
    # at 100 and 600 passengers only (the breaking points are rule F7 on its full output: about 20 seconds, too slow here).
    whole = readme_part("### 5.5 Elevators needed and the breaking point")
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
    slides = (ROOT / "site" / "slides" / "index.html").read_text(encoding="utf-8")
    assert "more than doubles by 500 passengers under Nearest Car, and by 600 under the other two" in slides


def test_every_rule_the_readme_names_links_to_its_row_with_the_whole_rule_as_hover_text():
    # Owner, 11 Dec: hovering a rule code in the README shows the rule; clicking it opens its row in the rules file.
    rules = (ROOT / "docs" / "assumptions.md").read_text(encoding="utf-8")
    text = {code: re.sub(r"[`*]", "", rule).strip()
            for code, anchor, rule in re.findall(r'^\| ([A-G]\d+) \| <a id="([a-z]\d+)"></a>([^|]*)\|', rules, re.M)
            if anchor == code.lower()}
    assert len(text) == len(re.findall(RULE_ROW, rules, re.M)), "every rule's row starts its text with <a id=\"its code\">"
    readme = re.sub(r"```.*?```", "", (ROOT / "README.md").read_text(encoding="utf-8"), flags=re.S)
    links = RULE_LINK.findall(readme)
    assert links, "the README names no rule"
    for code, anchor, title in links:
        assert anchor == code.lower() and code in text, f"{code} links to #{anchor}"
        expected = f"{code}: {text[code]}".replace("\\", "\\\\").replace('"', '\\"')
        assert title == expected, f"{code}'s hover text is not the rule as it reads now: run python scripts/refresh_rule_hovers.py"
    bare = re.findall(r"(?<![\w#/\[-])([A-DFG]\d{1,2})(?![\w\]])", RULE_LINK.sub("", readme))
    assert [code for code in bare if code in text] == [], "a rule named without its link"


def pia_example() -> list[tuple[int, str, int, int]]:
    """examples/pia-passed-over.csv, the README's example in 2.3, as request rows."""
    import csv

    with open(ROOT / "examples" / "pia-passed-over.csv", newline="") as file:
        return [(int(r["time"]), r["id"], int(r["source"]), int(r["dest"])) for r in csv.DictReader(file)]


def readme_part(heading: str, raw: bool = False) -> str:
    """The README from a heading to the next heading of the same or a higher level, as a reader sees it, or as written."""
    text = (ROOT / "README.md").read_text(encoding="utf-8") if raw else readme_as_read()
    level = heading.split(" ")[0]
    start = text.index(f"\n{heading}\n")
    stop = re.search(rf"\n#{{1,{len(level)}}} ", text[start + 1:])
    return text[start: start + 1 + stop.start()] if stop else text[start:]


KNOWN_LIMITS = ("**Speed under heavy overload.**", "**Under Round Robin or Nearest Car, or with a single elevator, someone further along can be passed again and again**",
                "**No upper limit on a request's time**")


def test_the_known_limits_are_findings_at_the_end_of_results_not_assumptions():
    # Fred, #122: "those are conclusions that we made after trying the algorithm"
    assumptions = readme_part("## 1. Assumptions, simplifications and trade-offs")
    limits = readme_part("### 5.7 Known limits")
    results = readme_part("## 5. Results")
    assert "Known limits" not in assumptions and not any(limit in assumptions for limit in KNOWN_LIMITS)
    assert all(limit in limits for limit in KNOWN_LIMITS)
    assert results.rstrip().endswith(limits.split("\n### ")[-1].rstrip()), "5.7 is the last part of Results"


HOW_IT_WORKS_OPENING = """## 2. How it works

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
- **The brief's example**: one elevator, and a passenger going from floor 1 to floor 5 at time 0, waits 1 time step and travels 5: 6 in all.

### 2.1"""


def test_how_it_works_opens_with_the_approved_lists_and_4_7_says_what_every_file_does_under_a_picture_of_a_run():
    # Fred, #122, round 2: "Yes, as written"; the code layout moves to "New 4.8 Where the code is". #134 (4.5 folded
    # in, so 4.8 is now 4.7), round 1: "Drawn picture"; round 2: the picture and a sentence per file "Yes, as in the draft".
    import html

    assert HOW_IT_WORKS_OPENING in readme_as_read()
    where = readme_part("### 4.7 Where the code is")
    files = [path.name for package in ("elevator", "elevator_tools") for path in sorted((ROOT / package).iterdir())
             if path.suffix in (".py", ".html")]
    for name in files:
        assert re.search(rf"^\s+{re.escape(name)}\s+\S", where, re.M), f"{name} on a line of its own, with what it does"
    description = re.search(r"!\[([^\]]+)\]\(docs/figures/code-layout\.svg\)", where).group(1)
    picture = (ROOT / "docs" / "figures" / "code-layout.svg").read_text(encoding="utf-8")
    assert html.unescape(re.search(r"<title>(.*?)</title>", picture).group(1)) == description
    shown = re.findall(r"\b([a-z_]+\.py)\b", " ".join(re.findall(r"<text[^>]*>([^<]*)</text>", picture)))
    assert set(shown) == {"cli.py", "inputs.py", "traffic.py", "simulation.py", "schedulers.py", "sweep.py", "model.py",
                          "reports.py", "animation.py", "comparison.py", "experiments.py", "charts.py"}
    assert set(shown) <= set(files) and all(name in description for name in shown)


@pytest.mark.slow
def test_section_4_shows_what_each_command_really_prints_and_lists_its_real_commands_and_options(tmp_path):
    # Fred, #134, round 1: "Table first": the four commands in a table, then each with a sample of its real output.
    import os

    def output(*arguments: str) -> str:  # from an empty folder, so `run` prints the default output/ paths
        return subprocess.run([sys.executable, "-m", "elevator", *arguments], cwd=tmp_path, capture_output=True,
                              text=True, check=True, env={**os.environ, "PYTHONPATH": str(ROOT)}).stdout

    part = readme_part("## 4. How to run it")
    run_sample, compare_sample, weights_sample, _tree = re.findall(r"```text\n(.*?)```", part, re.S)
    assert run_sample == output("run", str(ROOT / "examples" / "brief_sample.csv"))
    assert compare_sample in output("compare", "--pattern", "morning")
    assert weights_sample in output("experiment", "weights", "--pattern", "morning")
    overview = part.split("\n### ")[0]
    commands = re.search(r"\{([a-z,-]+)\}", output("--help")).group(1).split(",")
    assert re.findall(r"^\| \[`([a-z-]+)", overview, re.M) == commands
    experiments = re.search(r"\n\s+\{([a-z,-]+)\}", output("experiment", "--help")).group(1).split(",")  # the NAME choices
    assert re.findall(r"^\| `([a-z-]+)` \|", readme_part("### 4.3 Try one setting at several values: `experiment`"), re.M) == experiments
    compare_options = output("compare", "--help")
    added = re.findall(r"^\| `(--[a-z-]+)", readme_part("### 4.2 Compare the schedulers: `compare`"), re.M)
    assert added and all(f" {option} " in compare_options for option in added)
    charts = re.findall(r"\(docs/figures/((?:weight-tradeoff|breaking-point|elevators-needed|wait-by-load-\w+)\.svg)\)", readme_as_read())
    assert len(charts) == 6 and "six SVG files" in overview
    assert "the README's six charts again" in readme_part("### 4.4 Redraw the README's charts: `charts`")


def test_section_2_3_shows_the_page_itself_when_both_pass_pia_and_when_lowest_added_time_takes_her():
    # Fred, #124: "Time 4 and time 238", screenshots of the page, not a redrawing. The runs decide the two moments: round
    # robin first leaves Pia behind at 4 (both buildings do, the same step), and Lowest Added Time boards her (22 since #126).
    from elevator.simulation import Config, simulate

    runs = {name: simulate(pia_example(), Config(elevators=2, floors=10, capacity=4), name) for name in ("round-robin", "lowest-added-time")}
    first_left_behind = {name: min(e.time for e in run.events if e.passenger == "Pia" and e.kind == "left_behind")
                         for name, run in runs.items()}
    moments = (first_left_behind["round-robin"], runs["lowest-added-time"].passengers["Pia"].boarded)
    assert moments == (4, 22)
    assert first_left_behind["lowest-added-time"] == 4
    part = readme_part("### 2.3 How Lowest Added Time meets the brief")
    shots = re.findall(r"!\[[^\]]+\]\((docs/figures/[\w.-]+)\)", part)
    assert shots == [f"docs/figures/passed-over-{t}.png" for t in moments]
    assert all((ROOT / shot).read_bytes().startswith(b"\x89PNG") for shot in shots)
    assert not (ROOT / "docs" / "figures" / "passed-over.svg").exists(), "the redrawing is gone"


def test_section_2_1_shows_caras_example_as_a_picture_in_the_pages_look():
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
    part = readme_part("### 2.1 Lowest Added Time")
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


def section_5_1_table() -> dict[tuple[str, str], dict[str, str]]:
    """README 5.1's three tables: (pattern, scheduler) → each figure under its column's heading."""
    return {(pattern, name): dict(zip(headings[1:], figures))
            for pattern, (headings, *rows) in pattern_tables(readme_part("### 5.1 The three schedulers compared")).items()
            for name, *figures in rows}


@pytest.mark.slow
def test_the_comparison_in_5_1_matches_a_fresh_run_of_its_command():
    readme = readme_part("### 5.1 The three schedulers compared")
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
    stated = {key: list(figures.values()) for key, figures in section_5_1_table().items()}
    assert len(stated) == 9 and stated == fresh, "README 5.1 no longer matches `compare --seeds 10`: copy the new table"
    # #155: the paired t-test table under the trust table, and what its bullets say about it
    rows = [line.strip("| ").split(" | ") for line in readme.splitlines() if re.match(r"\| (Nearest Car|Round Robin), ", line)]
    assert len(tests) == 6 and {row[0]: row[1:] for row in rows} == tests, "README 5.1's t-tests no longer match the command"
    lows, ts = [float(test[1].split()[0]) for test in tests.values()], [float(test[2]) for test in tests.values()]
    assert f"Even the lowest end of every range is above {int(min(lows))} time steps" in readme
    assert f"t is {int(min(ts))} to {int(max(ts))}, far beyond 2.26, the line for p = 0.05" in readme
    from elevator_tools.comparison import critical_t, two_sided_p
    assert f"{critical_t(9):.2f}" == "2.26" and 6 * two_sided_p(min(ts), 9) < 0.001  # "multiplies each p by 6, and every p is still below 0.001"


@pytest.mark.slow
def test_the_t_test_worked_through_in_5_1_is_its_rows_own_calculation():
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

    readme = readme_part("### 5.1 The three schedulers compared")
    config, totals = Config(), {"lowest-added-time": [], "nearest-car": []}
    for seed in range(1, 11):
        rows = generate("evening", TRAFFIC_DEFAULTS["passengers"], config.floors, TRAFFIC_DEFAULTS["duration"], seed)
        for name, values in totals.items():
            values.append(simulate(rows, config, scheduler_named(name, None, False)).summary.total_average)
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
    assert "(9 degrees of freedom: 10 − 1)" in readme and "whose range starts lowest (in green)" in readme
    lows = {row: float(cells[1].split()[0]) for row, *cells in (line.strip("| ").split(" | ") for line in readme.splitlines()
            if re.match(r"\| (Nearest Car|Round Robin), ", line))}
    assert min(lows, key=lows.get) == "Nearest Car, evening" and lows["Nearest Car, evening"] == round(mean - cut * error, 2)


def test_the_two_bell_curves_in_5_1_draw_the_worked_rows_own_figures():
    # Fred, 2026-12-14 (#163): "Could you simplify and add a bell curve graph maybe that helps understanding? What is the
    # 1.96 you refer to?" Each picture's description is its title, and, read off its own axis, every curve, cut-off and
    # shaded part is where the calculation puts it; t and the standard error are steps 3 and 4's, which the run checks.
    import xml.etree.ElementTree as ET
    from html import unescape
    from statistics import NormalDist

    from elevator_tools.comparison import critical_t, two_sided_p

    readme, svg = readme_part("### 5.1 The three schedulers compared"), "{http://www.w3.org/2000/svg}"
    error = float(re.search(r"÷ √10 = [\d.]+ ÷ [\d.]+ = \*\*([\d.]+)\*\*", readme).group(1))
    t = float(re.search(r"t\*\* is the average gap counted in standard errors: [\d.]+ ÷ [\d.]+ = \*\*([\d.]+)\*\*", readme).group(1))
    cut, normal = critical_t(9), NormalDist().inv_cdf(0.975)
    t_curve = lambda x: (1 + x * x / 9) ** -5  # Student's t for 9 degrees of freedom, up to a constant
    teal, gold, grey, white = "#4fd1c5", "#f6c35b", "#9aa6b8", "#dde3ee"

    def read(name: str, right: str, labels: tuple[str, ...]) -> dict:
        picture = (ROOT / "docs" / "figures" / f"{name}.svg").read_text(encoding="utf-8")
        title = unescape(re.search(r"<title>(.*?)</title>", picture).group(1))
        assert f"![{title}](docs/figures/{name}.svg)" in readme, name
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


def test_the_next_callers_delay_example_in_5_6_is_what_the_scheduler_computes():
    # Fred, 2026-12-13 (#161): "this is still very cryptic [...] Where is the formula to make things clearer?"
    from elevator.model import Call, ElevatorView
    from elevator.schedulers import CALL_HISTORY_SHARE, CALLS_KEPT, CallHistory, _replay, scheduler_named

    part = readme_part("### 5.6 With call history")
    now, calls = 300, 240  # 240 calls from floor 1 in the last 300 time steps, nobody else
    elevators = [ElevatorView(name, floor, None, None, 10, (), ()) for name, floor in (("E1", 1), ("E2", 5))]
    new = Call("new", now, 2, 40)

    def history() -> CallHistory:  # what the scheduler holds when it weighs the call: the new call counts too (C10)
        made = CallHistory()
        for k in range(calls):
            made.add(Call(f"p{k}", now - calls + 1 + k, 1, 30), now - calls + 1 + k)
        made.add(new, now)
        return made

    assert CALLS_KEPT == 300 and CALL_HISTORY_SHARE == 0.1
    free = [_replay(view, now)[1] for view in elevators]
    for i, view in enumerate(elevators):
        arrivals, free_with_call, _ = _replay(view, now, new)
        own, busy = arrivals["new"] - now, free_with_call[0] - free[i][0]
        assert own == busy == (41, 43)[i]
        delay = history().next_callers_delay(free, i, free_with_call, now)
        if view.name == "E1":  # floor 1 waits 4 steps longer for E2 from floor 5, floor 2 2 steps longer
            floor_1, floor_2 = calls / CALLS_KEPT * busy * 4 / 2, 1 / CALLS_KEPT * busy * 2 / 2
            assert delay == pytest.approx(floor_1 + floor_2)
            assert (f"{calls} ÷ {CALLS_KEPT} × {busy} × 4 ÷ 2 + 1 ÷ {CALLS_KEPT} × {busy} × 2 ÷ 2 = {floor_1:g} + "
                    f"{floor_2:.2f} = {delay:.2f}") in part
        else:
            assert delay == 0
        assert f"{own} + {CALL_HISTORY_SHARE * delay:.2f} = {own + CALL_HISTORY_SHARE * delay:.2f}" in part or (
            delay == 0 and f"{own} + 0 = {own}" in part)
    off, on = (scheduler_named("lowest-added-time", None, share) for share in (False, True))
    on._history = history()
    on._history._calls.pop()  # assign adds the new call itself
    assert [elevators[s.assign(new, elevators, now)].name for s in (off, on)] == ["E1", "E2"]
    assert "Without call history E1 takes the call (41 against 43). With it, E2 does" in part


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
def test_the_elevators_figures_in_5_5_match_a_fresh_run_of_their_command():
    # Fred, #165: a graph in place of the three tables; the figures the text keeps are re-run. 5.5 also backs the result
    # at the top: 3 elevators under Lowest Added Time against 6 under Nearest Car, in the morning.
    part = readme_part("### 5.5 Elevators needed and the breaking point")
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
def test_the_table_in_5_4_matches_a_fresh_run_of_its_command():
    part = readme_part("### 5.4 Express elevators and a sky lobby")
    assert "`python3 -m elevator experiment sky-lobby`" in part
    fresh = experiment_tables(command_output("experiment", "sky-lobby"))
    expected = [(pattern, totals[0], totals[1], totals[2], waits[1], waits[2], worst[1], worst[2])
                for pattern, (total_table, wait_table, worst_table) in fresh.items()
                for totals, waits, worst in zip(total_table, wait_table, worst_table)]
    stated = re.findall(r"^\| (Morning|Evening|Lunchtime) \| (\d+)" + r" \| ([\d.]+)" * 6 + r" \|$", part, re.M)
    assert len(expected) == 6 and stated == expected, "README 5.4's table no longer matches `experiment sky-lobby`"


@pytest.mark.slow
def test_the_table_in_5_2_matches_fresh_runs_of_its_commands():
    # Fred, 2026-12-13 (#147): the standard building's lead, beside three other buildings, each from `compare --seeds 10`.
    part = readme_part("### 5.2 In other buildings")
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


def test_every_check_in_section_3_links_to_the_first_line_of_its_test():
    part = (ROOT / "README.md").read_text(encoding="utf-8").split("\n## 3. ")[1].split("\n## 4. ")[0]
    assert not re.search(r"\]\(tests/test_\w+\.py#L\d+\)", part), "a link to a test's line without the test's name as hover text"
    links = re.findall(r'\[([^\]]*)\]\((tests/test_\w+\.py)#L(\d+) "(test_\w+)"\)', part)  # [x](tests/x.py#L12 "test_name")
    assert len(set(links)) >= 12, "section 3 links each check to the test that makes it"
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
def test_round_robin_and_nearest_car_fail_the_crowd_test_as_many_times_as_section_3_1_says():
    round_robin, nearest_car = len(failures("round-robin")), len(failures("nearest-car"))
    row = next(line for line in (ROOT / "README.md").read_text(encoding="utf-8").splitlines() if line.startswith("| **Every passenger is served eventually**"))
    row = links_as_their_text(row)
    assert f"in all {BUILDINGS} buildings; Round Robin fails it in {round_robin}, Nearest Car in {nearest_car} " in row
    assert f"The crowd test: in {BUILDINGS} made-up buildings" in row
    assert f"made to last {CROWD_UNTIL[1] // CROWD_UNTIL[0]} times longer" in row


def test_section_3_states_the_random_runs_as_the_always_true_checks_make_them():
    part = readme_part("## 3. How the results are checked")
    sizes = f"{MOST_ELEVATORS} elevators, {MOST_FLOORS} floors"
    assert f"one of {RANDOM_BUILDINGS} small buildings the computer makes up (up to {sizes} and {MOST_PASSENGERS} passengers)" in part
    assert f"The computer makes up {RANDOM_BUILDINGS} small buildings at random" in part
    assert part.count(f"more than {sizes} or {MOST_PASSENGERS} passengers") == 2  # 3.4 and 3.5


METHOD_PICTURE = (  # Fred, 2026-12-12 (#135): the four steps with one example each, and the arrow back; approved word for word
    "How the results are checked, in four steps. 1. Set the criteria: the brief's rules, which must hold in every run; "
    "the brief's measure, total time per passenger; my own criteria (3.1, 3.2, 3.3). For example, no elevator carries more "
    "than its capacity. 2. Check each one: tests for the brief's rules and my own criteria; GitHub runs every test on every "
    "push (3.1, 3.2, 3.3, 3.4). For example, capacity is checked after every stop. 3. Compare with simpler schedulers: Lowest "
    "Added Time against Nearest Car and Round Robin, on the same requests (5.1). For example, the same morning, run by all "
    "three. 4. Say what is not checked: the gaps and known limits, written down (3.5). For example, no real building's "
    "traffic. A dashed arrow goes from step 4 back to step 1: a gap found becomes a new criterion; Pia's case gave “no "
    "overbooking” (3.3).")


def test_section_3_opens_with_the_four_steps_and_their_picture():
    part = readme_part("## 3. How the results are checked")
    seen = re.sub(r"\[([^\]]*)\]\(#[^)]*\)", r"\1", part)  # each link to a heading as the words a reader sees
    steps = {step: re.findall(r"\(([\d., ]+)\)", rest) for step, rest in re.findall(r"^\d\. \*\*([^*]+)\*\*: (.*)$", seen, re.M)}
    assert steps == {"Set the criteria": ["3.1", "3.2", "3.3"], "Check each one": ["3.1, 3.2, 3.3, 3.4"],
                     "Compare with simpler schedulers": ["5.1"], "Say what is not checked": ["3.5", "2.3", "3.3"]}
    assert "The results are checked in four steps. These are the steps AI evaluation guides recommend." in part
    assert f"![{METHOD_PICTURE}](docs/figures/how-results-are-checked.svg)" in part
    picture = (ROOT / "docs" / "figures" / "how-results-are-checked.svg").read_text(encoding="utf-8")
    assert f"<title>{METHOD_PICTURE}</title>" in picture.replace("&#39;", "'")
    # Each box: its heading, its subsections, and its example, as the description says.
    for line in ["1. Set the criteria", "2. Check each one", "3. Compare with", "simpler schedulers", "4. Say what is",
                 "not checked", "3.1 · 3.2 · 3.3", "3.1 · 3.2 · 3.3 · 3.4", "5.1", "3.5", "For example: no elevator",
                 "carries more than its capacity", "For example: capacity is", "checked after every stop",
                 "For example: the same", "morning, run by all three", "For example: no real", "building's traffic",
                 "A gap found becomes a new criterion: Pia's case gave “no overbooking” (3.3)"]:
        assert f">{line}</text>" in picture, line
    # Its look (F15): teal headings, gold subsections, italic examples, three arrows forward and a dashed one back.
    assert len(re.findall(r'fill="#4fd1c5" font-weight="700">\d\. ', picture)) == 4
    assert len(re.findall(r'fill="#f6c35b" font-weight="600">\d\.', picture)) == 4
    assert len(re.findall(r'font-style="italic">For example: ', picture)) == 4
    assert picture.count('marker-end="url(#arrow)"') == 4 and picture.count('stroke-dasharray') == 1


def test_sections_3_1_to_3_3_share_one_table_shape():
    # Fred, 2026-12-12 (#135): one table, the test in its own column, explained once under the picture.
    part = readme_part("## 3. How the results are checked")
    assert ("3.1, 3.2 and 3.3 use one table: the criterion, how it is checked, the test that checks it (the link opens the "
            "test in the code), and the result: ✅ holds, ⚠️ partly, ❌ not done.") in part
    for heading in ["### 3.1 The brief's rules: they must hold in every run", "### 3.2 The brief's measure: total time per passenger",
                    "### 3.3 My own criteria"]:
        rows = [line for line in readme_part(heading).splitlines() if line.startswith("|")]
        assert rows[0] == "| Criterion | How it is checked | Test | Result |", heading
        assert all(row.count(" | ") == 3 for row in rows[2:]), f"{heading}: every row has its four cells"


def test_section_3_2_points_to_5_1_and_lists_the_checks_that_keep_the_comparison_fair():
    # Fred, 2026-12-13 (#144): how far to trust the comparison is "analysis iof the statistical significance of the
    # resutls", not a test: it lives in 5.1, and 3.2 keeps only the checks that pass or fail.
    part = links_as_their_text(readme_part("### 3.2 The brief's measure: total time per passenger"))
    assert ("The brief's measure is compared, not passed or failed: Lowest Added Time against Nearest Car and Round Robin, "
            "and how far to trust that comparison, are in 5.1. The tests here check only that the comparison is fair and that its figures are right.") in part
    rows = [line.split(" | ") for line in part.splitlines() if line.startswith("| **")]
    assert [row[0].strip("|* ") for row in rows] == ["Every scheduler gets the same passengers",
                                                      "The percentiles, the slowest passengers and the best possible total are worked out right",
                                                      "Call history is also run on traffics kept back"]
    assert [row[3].strip("| ") for row in rows] == ["✅"] * 3
    assert "summary has the best possible average total time" in rows[1][2]


def test_section_5_1_ends_with_how_far_to_trust_it_each_row_a_question_answered_in_words():
    # Fred, 2026-12-13 (#140): "why is their a check mark in Result?" The measure is compared, not passed: each row is a
    # question, answered in words, and every figure it quotes is the table's above it (#144 moved it here from 3.2).
    section, lead = readme_part("### 5.1 The three schedulers compared"), "**How far to trust this comparison.** Each row is a question to ask before trusting it.\n"
    assert lead in section
    part = links_as_their_text(section.split(lead)[1])
    table = section_5_1_table()
    patterns, (lowest_added_time, *others) = ("Morning", "Evening", "Lunchtime"), ("Lowest Added Time", "Nearest Car", "Round Robin")

    def figure(pattern: str, scheduler: str, column: str) -> float:
        return float(table[pattern, scheduler][column].rstrip("x"))

    worst = [figure("Morning", name, "Worst wait") for name in (lowest_added_time, *others)]  # #147: one measure for the slowest
    assert f"Morning, worst wait: {worst[0]:.1f} time steps, against {worst[1]:.1f} for Nearest Car and {worst[2]:.1f}" in part
    assert "Yes: the lowest average total time in the morning, evening and lunchtime." in part and all(
        figure(pattern, lowest_added_time, "Avg total") < figure(pattern, other, "Avg total") for pattern in patterns for other in others)
    won, run = zip(*(map(int, table[pattern, lowest_added_time]["Best in"].split(" of ")) for pattern in patterns))
    assert won == run and f"fastest in all {sum(run)} runs, and in all 150; with 50 traffics per pattern" in part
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
        "Does it help the slowest passengers too, not only the average?", "Was call history checked on traffics it was not tuned on?",
        "Is the difference bigger than chance?", "Does it hold on a real building's traffic?", "How close is it to the best possible?"]
    assert all(re.match(r"(Yes|Unlikely|Partly|No|Not known)\b", row[2]) for row in rows) and not re.search("[✅⚠❌]", part)


def test_section_3_5_says_what_is_not_checked_with_the_tests_own_sizes():
    # Fred, 2026-12-13 (#150): each gap in plain words: what is not checked, an example, and why it matters.
    part = readme_part("### 3.5 What is not checked")
    assert re.findall(r"^- \*\*([^*]+)\*\*:", part, re.M) == [
        "That everyone is served eventually, in every building", "The rules in bigger buildings", "Real traffic",
        "How close to the best possible schedule", "How a page looks"]
    assert (f"the crowd test makes up {BUILDINGS} such buildings, and under Lowest Added Time that passenger's wait does not grow "
            f"when the crowd lasts {CROWD_UNTIL[1] // CROWD_UNTIL[0]} times longer, in all of them") in part
    assert f"covers only the random buildings, kept small so that all {RANDOM_BUILDINGS} run in seconds" in part
    assert "such as section 5's 60 floors and 300 passengers" in part and (
        "a 60-floor building, 3 elevators of capacity 10, 300 passengers over 1,800 time steps" in readme_part("## 5. Results"))


def test_each_results_part_gives_each_fact_a_colour_shared_only_by_the_few_figures_that_show_it():
    # Fred, 2026-12-13 (#157): "You color the fact test words in blue and the 2/3 numbers in blue. Fact 2 [...] in orange
    # [...] Overall we dont want too many numbers colored". GitHub colours text only in its maths, $`\color{…}\text{…}`$.
    raw, results = (ROOT / "README.md").read_text(encoding="utf-8"), readme_part("## 5. Results", raw=True)
    for heading in re.findall(r"^### 5\.[1-6] .*$", results, re.M):
        lines = readme_part(heading, raw=True).splitlines()
        is_figure = (lambda line: line.startswith("|")) if "5.3" not in heading else (lambda line: line.startswith("- **The trade-off"))
        in_figures = Counter(match[0] for line in lines if is_figure(line) for match in COLOUR.findall(line))
        in_words = Counter(match[0] for line in lines if not is_figure(line) for match in COLOUR.findall(line))
        if "5.5" in heading:  # #165: graphs in place of its tables, so its figures sit beside their words in the bold line
            matches = [match for line in lines for match in COLOUR.findall(line)]
            in_figures = Counter(colour for colour, text in matches if re.fullmatch(r"[\d.,]+", text))
            in_words = Counter(colour for colour, text in matches if not re.fullmatch(r"[\d.,]+", text))
        assert set(in_figures) == set(in_words) != set(), f"{heading}: each colour in its words and its figures: {in_words}, {in_figures}"
        assert list(in_words) == list(COLOURS[:len(in_words)]), f"{heading}: its facts take the colours in order"
        assert max(in_figures.values()) <= 6, f"{heading}: too many figures in one colour: {in_figures}"
    assert "<details>" not in results and "<table>" not in results
    assert raw.count("$`") == raw.count("`$") == len(COLOUR.findall(raw)), "a maths span in the README that is not coloured text"
    assert {colour for colour, _ in COLOUR.findall(raw)} <= set(COLOURS)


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
