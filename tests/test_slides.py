"""The interview slides (site/slides/index.html, published at /slides/, E11 and E14): every figure with a decimal point
is one the README or the fairness weight chart states, so the slides cannot drift from the results they present; and
the charts they show are the README's, published beside them; the fairness weight slide's formula is the README's."""

import re
from pathlib import Path

from test_readme import readme_part, section_5_1_table

ROOT = Path(__file__).resolve().parent.parent
SLIDES = ROOT / "site" / "slides" / "index.html"
WEIGHTS = ("0", "0.25", "0.5", "1", "2", "4", "8")


def weight_blocks() -> dict[str, str]:
    """What each fairness weight button shows: the block marked data-weight="W", as text."""
    html = SLIDES.read_text(encoding="utf-8")
    blocks = re.findall(r'<div data-weight="([^"]+)"[^>]*>(.*?)</div>', html, flags=re.S)
    return {weight: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body)) for weight, body in blocks}


def test_each_fairness_weight_button_shows_the_charts_figures():
    chart = (ROOT / "docs" / "figures" / "weight-tradeoff.svg").read_text(encoding="utf-8")
    blocks = weight_blocks()
    assert sorted(blocks) == sorted(WEIGHTS)
    for weight in WEIGHTS:
        for pattern in ("Morning", "Evening", "Lunchtime"):
            total = re.search(rf"{pattern}, weight {re.escape(weight)}: average total ([\d.]+)<", chart).group(1)
            wait = re.search(rf"{pattern}, weight {re.escape(weight)}: mean per-run P95 wait ([\d.]+)<", chart).group(1)
            line = f"{pattern} {total} {wait}"  # a row of the table: average total, 95th percentile wait
            assert line in blocks[weight], f"weight {weight}: the slide does not show {line!r}"


def test_every_other_figure_on_the_slides_is_in_the_readme():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    html = SLIDES.read_text(encoding="utf-8")
    html = re.sub(r'<div data-weight="[^"]*".*?</div>', " ", html, flags=re.S)  # the weight lines: checked against the chart
    text = re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S))
    figures = set(re.findall(r"\d+\.\d+", text))
    assert len(figures) > 20, "the slides show too few figures: did the tables go?"
    missing = sorted(f for f in figures if not re.search(rf"(?<![\d.]){re.escape(f)}(?![\d])", readme))
    assert not missing, f"figures on the slides that the README does not state: {missing}"


def test_the_charts_on_the_slides_are_the_readmes_published_beside_them():
    shown = set(re.findall(r'<(?:img src|image href)="figures/([^"]+)"', SLIDES.read_text(encoding="utf-8")))
    assert sorted(shown) == ["wait-by-load-morning.svg", "weight-tradeoff.svg"]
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


LEAVES_OUT = [  # the owner's approved lines (#97), on slide 13 and in README 7.3
    "Movement: every floor takes one time step, and every stop one more however many people get on. A real elevator "
    "speeds up and slows down, and boarding ten people takes longer than boarding one.",
    "People: everyone is at the door when their elevator arrives, travels alone, and never gives up or takes the stairs. "
    "Capacity counts people, not wheelchairs, prams or trolleys, and nobody has priority.",
    "Building: elevators never break down, go out of service or get held at a floor, no floor is restricted, and there "
    "is no fire or power-cut mode.",
    "Traffic and measures: calls are spread at random over the period, not in bursts when a train arrives or a meeting "
    "ends, and only time is measured, not energy, wear or a crowded lobby.",
]


def plain(markup: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>|\*\*", "", markup))


def test_the_fairness_weight_slide_shows_the_readmes_formula():
    # Fred, 14 Dec (#164): "Same line on the slide": the slide and README 2.1 and 5.3 show one formula.
    html = SLIDES.read_text(encoding="utf-8")
    slide = re.search(r"<h2>The fairness weight</h2>(.*?)</section>", html, re.S).group(1)
    formula = "added time = the new passenger's time + weight × (each other passenger's delay, added up)"
    assert re.findall(r"<code>(added time = .*?)</code>", slide) == [formula]
    assert f"```text\n{formula}\n```" in readme_part("### 5.3 Fairness vs efficiency: the fairness weight")


def test_the_slides_and_the_readme_say_what_the_model_leaves_out_in_the_same_words():
    html = SLIDES.read_text(encoding="utf-8")
    slide = re.search(r"<h2>What the model leaves out</h2>(.*?)</section>", html, re.S).group(1)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    section = readme.split("### 7.3 What the model leaves out\n")[1].split("\n## ")[0]
    titles = re.findall(r"<section[^>]*>\s*(?:<[^h][^>]*>\s*)*<h2>([^<]*)</h2>", html)
    assert titles[-2:] == ["What the model leaves out", "What comes next"], titles[-3:]
    for line in LEAVES_OUT:
        assert line in plain(slide), f"slide: {line[:30]}"
        assert line in plain(section), f"README: {line[:30]}"


def test_the_call_history_bars_are_the_results_tables_traffics_as_the_readme_states_them():
    # Off is slide 6's Lowest Added Time on the same traffics; off and on are README 5.6's "X to Y (pattern)".
    html = SLIDES.read_text(encoding="utf-8")
    table = dict(re.findall(r'<tr><td>(\w+)</td><td class="best">([\d.]+)</td>', html))
    bars = {(pattern, switch): figure for pattern, switch, figure in
            re.findall(r'<span>(\w+), (off|on)</span><div class="bar[^"]*">([\d.]+)</div>', html)}
    readme = (ROOT / "README.md").read_text(encoding="utf-8").split("### 5.6 With call history\n")[1].split("\n### ")[0]
    stated = {pattern.capitalize(): (off, on) for off, on, pattern in
              re.findall(r"([\d.]+) to ([\d.]+) \((morning|evening|lunchtime)\)", readme)}
    assert sorted(table) == sorted(stated) == ["Evening", "Lunchtime", "Morning"]
    for pattern in table:
        assert bars[pattern, "off"] == table[pattern], f"{pattern}: the bar with the switch off is not the results table's"
        assert (bars[pattern, "off"], bars[pattern, "on"]) == stated[pattern], f"{pattern}: the bars are not README 5.6's"


HEADLINE = ("in a 60-floor building with 3 elevators and 300 passengers, Lowest Added Time's average wait was 27–47% shorter than "
            "Nearest Car's and its average trip, wait plus travel, 16–28% shorter; in morning traffic, 3 elevators under Lowest "
            "Added Time did better on average than 6 under Nearest Car")  # the owner's approved words (#113, scoped in #147)


def test_the_headline_on_slide_1_and_atop_the_readme_follows_the_results_tables():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    table = section_5_1_table()  # (pattern, scheduler): {column heading: figure}, from the README 5.1 table
    for column, words in (("Avg wait", "average wait was"), ("Avg total", "average trip, wait plus travel,")):
        shorter = [1 - float(table[p, "Lowest Added Time"][column]) / float(table[p, "Nearest Car"][column])
                   for p in ("Morning", "Evening", "Lunchtime")]
        assert f"{words} {round(100 * min(shorter))}–{round(100 * max(shorter))}%" in HEADLINE
    # morning: Lowest Added Time with 3 against Nearest Car with 6, in 5.5's bold line (its figures re-run in test_readme.py)
    three, six = re.search(r"3 elevators under Lowest Added Time do better on average than 6 under Nearest Car \(([\d.]+) "
                           r"against ([\d.]+)\)", readme_part("### 5.5 Elevators needed and the breaking point")).groups()
    assert float(three) < float(six)
    html = SLIDES.read_text(encoding="utf-8")
    opening = re.search(r'<section class="opening">(.*?)</section>', html, re.S).group(1)
    assert f"Same people: {HEADLINE}." in plain(opening)
    top = readme.split("\n**Watch it run:**")[0]
    assert f"**The result:** on the same people, {HEADLINE} ([Results](#5-results))." in top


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
    assert (f"{len(who)} rules, each written down with who settled it and why: {mine} settled by me ({partly} of them with "
            f"details left to defaults), {defaults} defaults the assistant chose, open to change, and {brief} from the brief.") in html
