"""The interview slides (site/slides/index.html, published at /slides/, E11 and E14): every figure with a decimal point
is one the README states, so the slides cannot drift from the results they present; slide 1's three figures and the
results slide's wait/ride bars follow README 5.1, the sky lobby bars 5.4; the fairness charts drawn on the slide plot the
README's fairness chart; the pictures are the README's, published beside them; the formula, the AI slide's counts of who
settled the rules and the leaves-out cards' headings follow the README and the rules file."""

import json
import re
from pathlib import Path

from test_readme import readme_part, section_5_1_table

ROOT = Path(__file__).resolve().parent.parent
SLIDES = ROOT / "site" / "slides" / "index.html"
WEIGHTS = ("0", "0.25", "0.5", "1", "2", "4", "8")


def test_the_fairness_charts_on_the_slide_plot_the_readme_charts_figures():
    # Fred, 14 Dec (#180): "Two panels, large": average total and worst wait at each weight, drawn on the slide in large
    # type from the figures the README's chart states.
    chart = (ROOT / "docs" / "figures" / "weight-tradeoff.svg").read_text(encoding="utf-8")
    html = SLIDES.read_text(encoding="utf-8")
    drawn = {measure: json.loads(data) for measure, data in
             re.findall(r'<svg class="line-chart" data-measure="([^"]+)" data-weights="[^"]*" data-series=\'([^\']+)\'', html)}
    assert sorted(drawn) == ["average total", "worst wait"]
    for measure, label in (("average total", "average total"), ("worst wait", "mean per-run worst wait")):
        for pattern in ("Morning", "Evening", "Lunchtime"):
            stated = [float(re.search(rf"{pattern}, weight {re.escape(w)}: {label} ([\d.]+)<", chart).group(1)) for w in WEIGHTS]
            assert drawn[measure][pattern] == stated, f"{measure}, {pattern}"
    assert re.findall(r'data-weights="([^"]*)"', html) == [",".join(WEIGHTS)] * 2


def test_every_other_figure_on_the_slides_is_in_the_readme():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    html = SLIDES.read_text(encoding="utf-8")
    text = re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S))
    figures = set(re.findall(r"\d+\.\d+", text))
    assert len(figures) > 20, "the slides show too few figures: did the tables go?"
    missing = sorted(f for f in figures if not re.search(rf"(?<![\d.]){re.escape(f)}(?![\d])", readme))
    assert not missing, f"figures on the slides that the README does not state: {missing}"


def test_the_charts_on_the_slides_are_the_readmes_published_beside_them():
    shown = set(re.findall(r'<img [^>]*src="figures/([^"]+)"', SLIDES.read_text(encoding="utf-8")))
    assert sorted(shown) == ["breaking-point.svg", "how-results-are-checked.svg", "passed-over-22.png", "passed-over-4.png"]
    for name in shown:
        assert (ROOT / "docs" / "figures" / name).exists(), f"no chart docs/figures/{name}"
    assert "cp -r docs/figures _site/slides/figures" in (ROOT / ".github" / "workflows" / "pages.yml").read_text()


def test_slide_3_moves_each_elevator_one_floor_or_one_stop_per_time_step():
    # Rule A4: a floor of travel takes one time step, and so does a stop. E1, from floor 3, stops at 6 and 9 for Cara
    # and at 13 for Anna and Ben; E2, from floor 1, stops at 6 and 9.
    def route(start, stops):
        floors, floor = [start], start
        for stop in stops:
            while floor != stop:
                floor += 1
                floors.append(floor)
            floors.append(floor)  # the stop itself
        return floors

    html = SLIDES.read_text(encoding="utf-8")
    played = {car: [int(f) for f in re.search(rf'elevator: "{car}", floors: \[([\d, ]+)\]', html).group(1).split(", ")]
              for car in ("e1", "e2")}
    assert played == {"e1": route(3, [6, 9, 13]), "e2": route(1, [6, 9])}
    assert re.search(r"#stops \{[^}]*display: grid;[^}]*margin: 0;", html), "the list of stops lost its layout"


def plain(markup: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>|\*\*", "", markup))


def test_the_fairness_weight_slide_shows_the_readmes_formula():
    # Fred, 14 Dec (#164): "Same line on the slide": the slide and README 2.1 and 5.3 show one formula.
    html = SLIDES.read_text(encoding="utf-8")
    slide = re.search(r"<h2>The fairness weight</h2>(.*?)</section>", html, re.S).group(1)
    formula = "added time = the new passenger's time + weight × (each other passenger's delay, added up)"
    assert re.findall(r"<code>(added time = .*?)</code>", slide) == [formula]
    assert f"```text\n{formula}\n```" in readme_part("### 5.3 Fairness vs efficiency: the fairness weight")


def test_the_leaves_out_slide_has_a_card_for_each_part_of_readme_7_3():
    # Fred, 14 Dec (#180): "Leaves-out cards": a card per part, headed as in README 7.3, with a short line.
    html = SLIDES.read_text(encoding="utf-8")
    slide = re.search(r"<h2>What the model leaves out</h2>(.*?)</section>", html, re.S).group(1)
    section = (ROOT / "README.md").read_text(encoding="utf-8").split("### 7.3 What the model leaves out\n")[1].split("\n## ")[0]
    titles = re.findall(r"<section[^>]*>\s*(?:<[^h][^>]*>\s*)*<h2>([^<]*)</h2>", html)
    assert titles[-2:] == ["What the model leaves out", "What comes next"], titles[-3:]
    assert re.findall(r"<h3>([^<]*)</h3>", slide) == re.findall(r"^- \*\*([^*:]+):\*\*", section, re.M)


HEADLINE = ("in a 60-floor building with 3 elevators and 300 passengers, Lowest Added Time's average wait was 27–47% shorter than "
            "Nearest Car's and its average trip, wait plus travel, 16–28% shorter; in morning traffic, 3 elevators under Lowest "
            "Added Time did better on average than 6 under Nearest Car")  # the owner's approved words (#113, scoped in #147)


def test_slide_1_and_the_results_slide_follow_the_results_tables():
    # Fred, 14 Dec (#180): "Big numbers, slide 1" and "Wait/ride bars": the README's headline as three figures, and
    # 5.1's average wait and time in the elevator as one split bar per scheduler.
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    table = section_5_1_table()  # (pattern, scheduler): {column heading: figure}, from the README 5.1 table
    html = SLIDES.read_text(encoding="utf-8")
    opening = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.search(r'<section class="opening">(.*?)</section>', html, re.S).group(1)))
    for column, words in (("Avg wait", "average wait was"), ("Avg total", "average trip, wait plus travel,")):
        shorter = [1 - float(table[p, "Lowest Added Time"][column]) / float(table[p, "Nearest Car"][column])
                   for p in ("Morning", "Evening", "Lunchtime")]
        span = f"{round(100 * min(shorter))}–{round(100 * max(shorter))}%"
        assert f"{words} {span}" in HEADLINE
        label = {"Avg wait": "shorter average wait than Nearest Car", "Avg total": "shorter average trip, wait plus travel"}[column]
        assert f"{span} {label}" in opening
    # morning: Lowest Added Time with 3 against Nearest Car with 6, in 5.5's bold line (its figures re-run in test_readme.py)
    three, six = re.search(r"3 elevators under Lowest Added Time do better on average than 6 under Nearest Car \(([\d.]+) "
                           r"against ([\d.]+)\)", readme_part("### 5.5 Elevators needed and the breaking point")).groups()
    assert float(three) < float(six)
    assert "3 beat 6 3 elevators under Lowest Added Time did better on average than 6 under Nearest Car, in morning traffic" in opening
    top = readme.split("\n**Watch it run:**")[0]
    assert f"**The result:** on the same people, {HEADLINE} ([Results](#5-results))." in top
    bars = re.findall(r'<div class="bar" data-pattern="(\w+)" data-scheduler="([\w ]+)">\s*<span class="wait" style="--v: ([\d.]+)">'
                      r'([\d.]+)</span>\s*<span class="ride" style="--v: ([\d.]+)"></span>\s*<b>([\d.]+)</b>', html)
    assert len(bars) == 9
    for pattern, scheduler, wait, wait_label, ride, total in bars:
        row = table[pattern, scheduler]
        assert (wait, wait_label, ride, total) == (row["Avg wait"], row["Avg wait"], row["Avg in elevator"], row["Avg total"])
    sky = re.findall(r'<div class="bar sky"><span class="(without|with)" style="--v: ([\d.]+)">([\d.]+)</span></div>', html)
    stated = {elevators: (without, with_) for elevators, without, with_ in re.findall(
        r"^\| Morning \| (\d) \| ([\d.]+) \| ([\d.]+) \|", readme_part("### 5.4 Express elevators and a sky lobby"), re.M)}
    assert sky == [("without", stated["3"][0], stated["3"][0]), ("with", stated["3"][1], stated["3"][1]),
                   ("without", stated["6"][0], stated["6"][0]), ("with", stated["6"][1], stated["6"][1])]


def test_the_ai_slide_follows_how_i_know_its_right_and_counts_who_settled_the_rules_in_the_rules_file():
    html = SLIDES.read_text(encoding="utf-8")
    titles = re.findall(r"<section[^>]*>\s*(?:<[^h][^>]*>\s*)*<h2>([^<]*)</h2>", html)
    i = titles.index("How I know it's right")
    assert titles[i + 1] == "How I built it with an AI assistant"
    who = [row.split("|")[3] for row in re.findall(r"^\| [A-Z]\d+ \|.*$", (ROOT / "docs" / "assumptions.md").read_text(
        encoding="utf-8"), re.M)]  # the "Settled by" cell of every rule
    mine = sum("Fred" in w for w in who)
    partly = sum("Fred" in w and "Default" in w for w in who)
    defaults = sum("Default" in w and "Fred" not in w for w in who)
    brief = len(who) - mine - defaults
    shown = plain(re.search(r"<h2>How I built it with an AI assistant</h2>(.*?)</section>", html, re.S).group(1))
    for words in (f"{len(who)} rules, each written down with who settled it and why", f"{mine} settled by me",
                  f"{partly} of them with details left to defaults", f"{defaults} defaults the assistant chose, open to change",
                  f"{brief} from the brief"):
        assert words in shown, words
    segments = re.findall(r'<span style="flex: (\d+); background: [^"]+">([^<]*)</span>', html)
    assert [int(n) for n, _ in segments] == [mine, defaults, brief]
    assert [label for _, label in segments] == [f"{mine} settled by me", f"{defaults} defaults", ""]
