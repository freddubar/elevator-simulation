"""The interview slides (site/slides/index.html, published at /slides/, E11 and E14): the deck tells the story Fred settled
part by part (#182), and every figure on it follows the README or the rules file, rounded where the slide says "about": the
results bars follow README 4.1, the dial sums Cara's example from 4.3, slide 7's trade-off bars 4.5's graphs (the median
and 95th percentile waits) and README 4.1 (the average wait), slide 8's two charts draw the figures of README 4.3's chart with notes
resting on its sentences, slide 9's two charts README 4.5's two graphs and its breaking point rule, slide 10's lines README
1.3, slide 11's time step README 1 and the simulation itself, the files and functions it names the code (README 3.5), slide
12's records the code and Jenny's run, slide 13's must-haves README 8, its goals README 1.3 and 4.1 and how they are checked README 5 and docs/checks.md
5.1, slide 14's rules and their examples the rules file, the sky lobby line 4.4, slide 16 README
2.1 and 7, the backup slide (E17) the example of docs/optimizer.md, run again here. No picture files: slides 5, 10 and 15 show
the room version (E16) of pages the site publishes (the morning
comparison at /room/, Jenny's case at /passed-over/, the same morning without and with a sky lobby at /sky-lobby-3/). No line
runs across a diagram or chart (#201)."""

import ast
import csv
import json
import re
from collections import Counter
from itertools import product
from pathlib import Path

from elevator.schedulers import LowestAddedTime
from elevator.simulation import Config, simulate
from test_readme import readme_as_read, readme_part, section_4_1_table, wait_by_load

ROOT = Path(__file__).resolve().parent.parent
SLIDES = ROOT / "site" / "slides" / "index.html"
WEIGHTS = ("0", "0.25", "0.5", "1", "2", "4", "8")  # the fairness weight experiment (README 4.3)

HOW = "How the simulation works: one step at a time"
MODEL = "The object model: what the engine passes around"
CHECKED = "Making sure I solved the brief's problem"
RULES = "50 written rules: what the brief requires, and what it leaves open"
RESULTS = "In the morning rush, the average wait is about half as long as with the 2 simpler algorithms"
TRADE_OFF = "Fairness against efficiency: each simpler rule wins one, Lowest Added Time wins both"
ELEVATORS = "How many elevators do you need?"

# The backup deck, opened at /slides/?backup only to answer a question (#183, E17).
BACKUP = ["Could an optimizer do better? Not when one person calls."]

# Fred, 15 Dec (#182): five parts, in this order (round 3), each settled in its own round; the shape approved in Chrome
# (round 12).
STORY = [
    # 1. The problem
    "Who should ride which elevator?", "The task, and why it's hard",
    # 2. My answer
    "Lowest Added Time: pick the elevator that adds the least time for everyone", "The dial: how much does the others' delay count?",
    "Two simpler rules, then all three on the same morning",  # slides 5 and 6 in one (round 15); #187: all three
    # 3. Does it work?
    RESULTS,
    TRADE_OFF,  # #214: the brief's fairness against efficiency, between the two simpler rules
    "A middle weight is best for both: the average and the 95th percentile",  # #189: the weight experiment as charts
    ELEVATORS,  # #241: README 4.5 in the main deck after all, for a 25-minute talk (it went to backup in #182)
    "A rule from the brief: nobody waits forever",
    # 4. How I went about it
    HOW,  # #225: the README explained it and no slide did
    MODEL,  # Fred, 20 Dec: "a slide where we explain the object model", then "should probably be added to the presentation"
    CHECKED, RULES,  # #222: the checks first ("maybe with 11 coming first"), and no workflow slide
    # 5. Limits and next steps
    "A bonus, tried in one layout: the sky lobby", "What I'd try next", "Questions?",
]


def html() -> str:
    return SLIDES.read_text(encoding="utf-8")


def plain(markup: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>|\*\*", " ", markup)).replace(" .", ".").replace(" ,", ",").replace(" :", ":")


def slide(title: str) -> str:
    """The text of the slide with this title, as the room reads it."""
    return plain(re.search(rf"<h[12][^>]*>{re.escape(title)}</h[12]>(.*?)</section>", html(), re.S).group(1))


def test_the_slides_tell_the_story_in_its_five_parts_in_order():
    sections = re.findall(r"<section([^>]*)>(.*?)</section>", html(), re.S)
    titles = [("backup" in kind, re.search(r"<h[12][^>]*>([^<]*)</h[12]>", s).group(1)) for kind, s in sections]
    assert titles == [(False, title) for title in STORY] + [(True, title) for title in BACKUP]  # E17: the backup slides come after
    assert not any("backup" in s for kind, s in sections if "backup" not in kind)  # and no link of the story leads to them
    # Fred, 15 Dec (#187): "dont call my algo mine. Call it Lowest Added Time".
    assert not re.search(r"\b(?:my rule|mine)\b", html(), re.I)  # text, titles and labels alike


def test_the_results_slide_rounds_the_readmes_morning_and_its_150_runs():
    # Fred, 15 Dec (#182): "One rush, clear number": the morning, rounded; evening and lunchtime are said aloud.
    table = section_4_1_table()
    # Fred, 15 Dec: riding first, "almost similar in all the cases", so the waiting stands out after it.
    bars = re.findall(r'<div class="bar" data-pattern="Morning" data-scheduler="([\w ]+)">\s*<span class="ride" style="--v: ([\d.]+)"></span>'
                      r'\s*<span class="wait" style="--v: ([\d.]+)">about (\d+)</span>', html())
    assert [b[0] for b in bars] == ["Lowest Added Time", "Nearest Car", "Round Robin"]
    for scheduler, ride, wait, about in bars:
        row = table["Morning", scheduler]
        assert (wait, ride) == (row["Avg wait"], row["Avg in elevator"]) and int(about) == round(float(wait)), scheduler
    mine, nearest = (float(table["Morning", s]["Avg wait"]) for s in ("Lowest Added Time", "Nearest Car"))
    assert 0.4 < mine / nearest < 0.6  # "about half as long"
    shown = slide(RESULTS)
    assert "average ride average wait per person, over 10 mornings, in time steps Lowest Added Time about 27" in shown  # the key names the measure (#232)
    assert "Lowest Added Time was best in all 150." in shown
    assert ("beats Nearest Car and Round Robin in all 150 runs, each on the same passengers: if they were equally good, that would "
            "be like a coin landing heads 150 times in a row") in readme_part("### 4.1 The three schedulers compared")
    # #225: why it wins, between the gain and the 150 runs: README 4.1's reason, and rule C1's. The reason first written was the
    # stops an elevator still has to make; runs showed the floors it still has to travel explain more of the lead.
    # Fred, 20 Dec: Round Robin's reason first, from README 4.1 ("Round Robin ignores where the elevators are").
    why = ("Why: Round Robin ignores where the elevators are. Nearest Car looks at how close an elevator is now, not at how far it still has to travel before it picks you up. "
           "Lowest Added Time plays the whole route first.")
    assert shown.index("the whole gain is in the wait.") < shown.index(why) < shown.index("Same people under all three rules")
    reasons = readme_part("### 4.1 The three schedulers compared")
    assert "Nearest Car looks only at how close an elevator is, not at how far it still has to travel before it can pick the passenger up" in reasons
    assert "**Most of the lead comes from the replay.**" in reasons
    assert "Round Robin ignores where the elevators are" in reasons
    # For example: E2 is at floor 6 on its way up to 50, E1 at floor 20 coming down to 1, and you call at floor 1.
    calls, waits = [(0, "down", 40, 1), (54, "up", 1, 50), (60, "you", 1, 30)], {}
    for scheduler in ("nearest-car", "lowest-added-time"):
        run = simulate(calls, Config(elevators=2, floors=60), scheduler)
        assert run.positions[60] == (20, 6)
        waits[scheduler] = (run.passengers["you"].elevator, run.passengers["you"].wait)
    assert waits == {"nearest-car": ("E2", 95), "lowest-added-time": ("E1", 20)}
    # Fred, 15 Dec: "We should explain what kind of parameters for these rushes": the README's standard set-up, patterns and
    # other buildings.
    results = readme_part("## 4. Results")
    assert "a 60-floor building, 3 elevators of capacity 10, 300 passengers over 1,800 time steps" in results
    assert "One rush: 300 people calling at random over 1,800 time steps, in a 60-floor building with 3 elevators of 10." in shown
    assert "morning (about 80% of trips start at floor 1 going up)" in (ROOT / "docs" / "assumptions.md").read_text(encoding="utf-8")
    assert "Morning: about 80% start at floor 1, going up." in shown


def test_the_trade_off_slide_shows_the_readmes_morning_median_and_95th_percentile_wait_for_each_rule():
    # Fred, 16 Dec (#214): "Or even illustrate it with some data? It would be useful as it is explicitly mentioned in the
    # brief". He chose a slide of its own after the results, two measures per rule, and "A: bars, morning", as #182's "One
    # rush, clear number". #221: "this conlcusion doesnt tie to the numbers in the bar chart above. Also the bar chart
    # doesn't really show much difference in efficiency" between the two simpler rules: the median and the worst wait.
    table, median = section_4_1_table(), wait_by_load("Morning", "P50")
    # Fred, 20 Dec: "use 95th percentile on slide 7 too", as slide 8 does; README 4.5's graph, like the median.
    p95 = wait_by_load("Morning", "P95")
    stated = {"median": lambda name: median[name], "p95 wait": lambda name: p95[name]}
    # Each bar and its name in the scheduler's colour (E16), the one map the results slide uses too.
    bars = re.findall(r'<span data-scheduler="([\w ]+)">\1</span><div class="tbar" data-measure="([^"]+)" data-scheduler="\1">'
                      r'<span style="--v: ([\d.]+)"></span><b>(\d+)</b>( <em>shorter</em>)?</div>', html())
    assert [(measure, name) for name, measure, *_ in bars] == [
        (measure, name) for measure in stated for name in ("Lowest Added Time", "Nearest Car", "Round Robin")]
    assert ".tbars > span, .panel-key [data-scheduler] { color: var(--scheduler); }" in html()
    scale = re.search(r"\.tbar span \{[^}]*background: var\(--scheduler\); width: calc\(var\(--v\) / var\(--max, (\d+)\) \* 78%\); \}", html())
    for name, measure, value, rounded, shorter in bars:
        assert value == stated[measure](name) and int(rounded) == round(float(value)), (measure, name)
        assert float(value) < int(scale.group(1)), (measure, name)  # every bar inside its panel
    # "shorter" marks the simpler rule that wins each measure: Nearest Car the median, Round Robin the 95th percentile wait.
    assert [(measure, name) for name, measure, *_, shorter in bars if shorter] == [("median", "Nearest Car"), ("p95 wait", "Round Robin")]
    shown = slide(TRADE_OFF)
    assert "Efficiency Median wait, morning" in shown and "Fairness 95th percentile wait, morning" in shown
    results, section = readme_part("## 4. Results"), readme_part("### 4.3 Fairness vs efficiency: the fairness weight")
    assert "The worst wait is each run's longest wait" in results and "the median wait is the wait of the passenger in the middle: half wait less, half more" in results
    # The brief's two words, as README 4.3 puts them.
    assert "(most passengers served quickly)" in section and "(nobody left far behind)" in section
    assert "The brief's bonus. Efficiency: most people are served quickly. Fairness: nobody is left far behind." in shown
    # The conclusion quotes the bars themselves, and nothing else (#221): the whole last line. Above it, why slide 6's waits are
    # longer (#232, Fred: "I would imagine efficiency in the second slide would be the same numbers as in the first slide").
    bar = {(measure, name): rounded for name, measure, _, rounded, _ in bars}
    # Fred, 20 Dec: the line on why the median is below slide 6's average left the slide.
    assert "the same 10 random runs for each pattern" in results
    assert shown.strip().endswith(
            f"Median: half the people wait less, half more. "
            f"Evening and lunchtime split the same way. Same building and same 10 mornings as slide 6, in time steps. "
            f"Under Nearest Car, the median wait is {bar['median', 'Nearest Car']} time steps, against "
            f"{bar['median', 'Round Robin']} under Round Robin; but its 95th percentile wait is {bar['p95 wait', 'Nearest Car']}, against "
            f"{bar['p95 wait', 'Round Robin']}. Lowest Added Time is shorter on both.")
    # "Evening and lunchtime split the same way": in every rush, Nearest Car the shorter median, Round Robin the shorter 95th
    # percentile, Lowest Added Time the shortest of all on both.
    for pattern in ("Morning", "Evening", "Lunchtime"):
        for measure in ("P50", "P95"):
            waits = {name: float(wait) for name, wait in wait_by_load(pattern, measure).items()}
            assert min(waits, key=waits.get) == "Lowest Added Time", (pattern, measure)
            assert (waits["Nearest Car"] < waits["Round Robin"]) == (measure == "P50"), (pattern, measure)
    # Checked in every pattern by test_readme's test of this sentence.
    assert "In every pattern, Nearest Car has the shorter median wait and Round Robin the shorter worst wait" in section


def test_the_elevators_slide_shows_both_sides_of_readme_4_5_from_its_two_graphs():
    # Fred, 17 Dec (#241): "B: elevators + breaking point", in the main deck after the weight slide, for a 25-minute talk.
    section = readme_part("### 4.5 Elevators needed and the breaking point")
    needed = (ROOT / "docs" / "figures" / "elevators-needed.svg").read_text(encoding="utf-8")
    load = (ROOT / "docs" / "figures" / "breaking-point.svg").read_text(encoding="utf-8")
    # Left: the average total time with 2 to 6 elevators, a line per scheduler, from README 4.5's graph (Fred, 20 Dec: "Wouldnt it be
    # better to have a graph for the average total time too (instead of bars)? It would keep things consistent"). 1 elevator is left
    # out: Lowest Added Time's 584 would flatten every other line.
    counts, totals, marked = re.search(r'<svg data-measure="average total" data-x="([\d,]+)" data-x-label="\{x\} elevators" '
                                       r'data-series=\'([^\']+)\' data-notes=\'([^\']+)\'', html()).groups()
    counts, totals, marked = counts.split(","), json.loads(totals), json.loads(marked)
    assert counts == ["2", "3", "4", "5", "6"] and list(totals) == ["Lowest Added Time", "Nearest Car", "Round Robin"]
    for name, figures in totals.items():
        assert [f"{v:.2f}" for v in figures] == [re.search(rf"<title>{name}, {n} elevators: average total ([\d.]+)</title>", needed).group(1)
                                                for n in counts], name
    assert float(re.search(r"<title>Lowest Added Time, 1 elevator: average total ([\d.]+)</title>", needed).group(1)) > 500
    # The two points the last line compares, circled.
    assert marked == [{"kind": "point", "series": "Lowest Added Time", "x": "3", "text": f"3 elevators: {round(totals['Lowest Added Time'][1])}"},
                      {"kind": "point", "series": "Nearest Car", "x": "6", "text": f"6 elevators: {round(totals['Nearest Car'][4])}"}]
    # Right: the 95th percentile wait with 3 elevators as people grow, each line from README 4.5's breaking point graph.
    loads, series, notes = re.search(r'<svg data-measure="p95" data-x="([\d,]+)" data-x-label="\{x\} people" data-series=\'([^\']+)\' '
                                     r'data-notes=\'([^\']+)\'', html()).groups()
    loads, series, notes = loads.split(","), json.loads(series), json.loads(notes)
    assert loads == ["100", "200", "300", "400", "500", "600"] and list(series) == ["Lowest Added Time", "Nearest Car", "Round Robin"]
    for name, figures in series.items():
        assert figures == [float(re.search(rf"<title>{name}, 3 elevators, {n} passengers: mean per-run P95 wait ([\d.]+)<", load).group(1))
                           for n in loads], name
    # Where each breaks, by README 4.5's rule: the first load at which the wait is more than twice the wait with 100 people.
    assert "A scheduler breaks at the first load where its 95th percentile wait is more than twice its value at 100 passengers" in section
    breaks = {name: next(n for n, v in zip(loads, figures) if v > 2 * figures[0]) for name, figures in series.items()}
    assert breaks == {"Lowest Added Time": "600", "Nearest Car": "500", "Round Robin": "600"}
    assert "With 3 elevators: Nearest Car at 500 passengers in every pattern, Round Robin at 600, and Lowest Added Time at 600 in morning" in section
    # Its key: the three schedulers' names, each in its colour (E16), the colour of its line.
    assert re.findall(r'<p class="panel-key small">(.*?)</p>', html())[0] == "".join(
        f'<span data-scheduler="{name}">{name}</span> ' for name in series).strip()
    assert ".tbars > span, .panel-key [data-scheduler] { color: var(--scheduler); }" in html()
    assert notes == [{"kind": "point", "series": "Nearest Car", "x": breaks["Nearest Car"], "text": f"Nearest Car breaks at {breaks['Nearest Car']}"}]
    shown = slide(ELEVATORS)
    # Fred, 20 Dec: "one sentence at the top trying to explain what the graphs show", and headings that say what each measures.
    assert shown.strip().startswith(
        "Left: the same 300 people with 2 to 6 elevators. Right: the same 3 elevators with 100 to 600 people. Results are averages for "
        "10 morning runs for each algo. Average total time, by number of elevators")  # README 4.5's two sides
    assert "**Fewer or more elevators, the same 300 passengers.**" in section and "**More passengers, the same 3 elevators: the breaking point.**" in section
    assert "95th percentile wait, by number of people" in shown
    # The last line: README 4.5's first sentence, rounded as the bars are; only the average, the one figure both bars show (Fred,
    # 18 Dec: "Shorter: only 59 against 61 (Recommended)").
    mine, nearest = (float(f) for f in re.search(
        r"3 elevators under Lowest Added Time do better on average than 6 under Nearest Car \(([\d.]+) against ([\d.]+)\)", section).groups())
    assert shown.strip().endswith(f"In the morning, 3 elevators with Lowest Added Time beat 6 with Nearest Car on the average total time: "
                                  f"{round(mine)} against {round(nearest)}.")


def test_the_jenny_slide_plays_her_case_live_from_the_page_the_site_publishes():
    # Fred, 15 Dec (#191): "Live, like slide 5": README 1.3's case, Round Robin and Lowest Added Time, Jenny followed.
    assert not re.findall(r"<img ", html())  # no pictures: the slides' animations are pages the site publishes
    frames = re.findall(r'<iframe data-src="([^"]+)"', html())
    assert frames[1] == "../passed-over/?room&amp;follow=Jenny&amp;pace=2&amp;t=0"
    # Fred, 16 Dec (#211): "B: animation left, full height": the page beside its lines, not above them.
    assert re.search(r'<div class="live-side">\s*<div class="frame"><iframe data-src="../passed-over/[^>]*></iframe></div>\s*'
                     r'<div class="live-notes">', html())
    # Fred, 16 Dec (#195): "the simulation is going too fast"; he chose 2 time steps a second for Jenny, slide 5 as it is.
    # Fred, 16 Dec: "The simulation on 5.3 is too fast and there is some blinking": slide 5's morning at 10 a second.
    assert "pace=10" in frames[0]
    pages = (ROOT / ".github" / "workflows" / "pages.yml").read_text()
    assert ("compare examples/jenny-passed-over.csv --elevators 2 --floors 10 --capacity 4 --schedulers "
            "lowest-added-time-overbooking,lowest-added-time --out-dir build-site/passed-over") in pages and "docs/figures" not in pages
    jenny = readme_part("### 1.3 How Lowest Added Time meets the brief")
    shown = slide("A rule from the brief: nobody waits forever")
    # #211 (Fred, 16 Dec): the crowd in the lobby, Jenny at floor 6; the rule with overbooking allowed beside it.
    assert ("- **The crowd**: 8 people call from floor 1 at time 0, then at time 12 and every 20 time steps" in jenny
            and "- **Jenny** calls from floor 6" in jenny
            and "- **The building**: 2 elevators of capacity 4" in jenny)
    assert "A crowd of 8 calls at floor 1 about every 20 steps; Jenny calls at floor 6, going up. 2 elevators of 4 people." in shown
    assert "with a single elevator no scheduler can help her" in jenny and "(With a single elevator no rule can help her.)" in shown
    assert "she waits 1,015 time steps" in jenny and "With overbooking allowed, her elevator fills up at floor 1 on every trip and passes her." in shown
    assert "E1 fills up at floor 1 on every trip and passes her full" in jenny
    assert "having waited 26 time steps" in jenny and "With no overbooking, she boards after 26 steps." in shown
    # Fred, 16 Dec (#191): the crowd test ("another case where the brief conditions are not satisfied") and what no overbooking is.
    crowd = readme_part("## 5.1 The brief's rules: they must hold in every run", page="docs/checks.md")
    assert "the crowd is made to last 3 times longer" in crowd
    assert "Lowest Added Time passes the crowd test in all 30 buildings; Round Robin fails it in 18, Nearest Car in 2" in crowd
    rules = (ROOT / "docs" / "assumptions.md").read_text(encoding="utf-8")
    assert "it does not assign a call to an elevator if the replay (C9) shows that someone assigned to that elevator before the call would be left behind" in rules and "If every elevator would" in rules
    assert "No overbooking: nobody is sent to an elevator to take a seat someone was given earlier, unless every elevator would." in shown


def test_the_jenny_slide_plays_one_building_at_a_time_with_each_comment_at_its_step():
    # Fred, 20 Dec: "first introduce the notion of overbooking right after" the crowd line; "have the simulations not work at the
    # same time. First run the left one, then the right one ... with some comments printing out as the simulation runs".
    shown = slide("A rule from the brief: nobody waits forever")
    assert shown.index("2 elevators of 4 people.") < shown.index("Overbooking: an elevator is promised to more people than it can hold")
    section = re.search(r"<h2>A rule from the brief: nobody waits forever</h2>(.*?)</section>", html(), re.S).group(1)
    runs = re.findall(r'<div class="run" data-step="(\d)" data-to="\1" data-building="(\d)" data-until="(\d+)">(.*?)</div>', section, re.S)
    assert [(step, building) for step, building, *_ in runs] == [("1", "0"), ("2", "1")]  # left, then right
    assert '<div class="conclusion" data-step="3">' in section
    with open(ROOT / "examples" / "jenny-passed-over.csv", encoding="utf-8") as f:
        rows = [(int(r["time"]), r["id"], int(r["source"]), int(r["dest"])) for r in csv.DictReader(f)]
    building = Config(elevators=2, floors=10, capacity=4)
    left, right = (simulate(rows, building, scheduler) for scheduler in (LowestAddedTime(allow_overbooking=True), "lowest-added-time"))
    comments = [dict((int(at), plain(text).strip()) for at, text in re.findall(r'<p data-at="(\d+)">(.*?)</p>', body)) for *_, body in runs]
    for (_, _, until, _), said in zip(runs, comments):
        assert all(f"Step {at}:" in text for at, text in said.items()) and max(said) < int(until)  # each shown before the pause

    def jenny(result, kind):
        return [e.time for e in result.events if e.passenger == "Jenny" and e.kind == kind]

    # Left: given E1 at 1, left behind at 7, 27, 47 and on every 20 steps, 1,015 steps in all.
    assert [(e.time, e.elevator) for e in left.events if e.passenger == "Jenny" and e.kind == "assigned"][0] == (1, "E1")
    assert jenny(left, "left_behind")[:3] == [7, 27, 47] == sorted(at for at in comments[0] if at > 1)
    assert left.passengers["Jenny"].wait == 1015 and "she waits 1,015 steps." in comments[0][47]
    # Right: left behind once at 7; at 12 E1 takes 3 of the new crowd; she boards at 27, after 26 steps.
    assert jenny(right, "left_behind") == [7] and jenny(right, "boarded") == [27] and right.passengers["Jenny"].wait == 26
    assert sorted(e.elevator for e in right.events if e.kind == "assigned" and e.time == 12) == ["E1"] * 3 + ["E2"] * 5
    assert "E1 takes only 3 of them" in comments[1][12] and "Step 27: Jenny boards E1, after 26 steps." == comments[1][27]
    # The overbooking line's example: with overbooking, the crowd at 12 is given E1 too (4 places), and fills it before floor 6.
    assert sorted(e.elevator for e in left.events if e.kind == "assigned" and e.time == 12) == ["E1"] * 4 + ["E2"] * 4


def test_the_object_model_slide_names_the_codes_records_with_jennys_values():
    # Fred, 20 Dec: "Improve that so that in a second people can understand the different objects with their most important
    # attributes and how they interact together"; "Where is the step happening?" Each box: a class in the file it names, the
    # fields it shows among that class's own, and Jenny's values at step 1 of her run with no overbooking.
    section = re.search(rf"<h2>{re.escape(MODEL)}</h2>(.*?)</section>", html(), re.S).group(1)
    boxes = re.findall(r'<div class="obj[^"]*" style="grid-area: \w+"><h3><code>(\w+)</code><span class="file">([\w.]+)</span></h3>'
                       r'<p class="role">[^<]+</p>(.*?)</div>', section, re.S)
    assert [name for name, *_ in boxes] == ["Request", "Call", "Scheduler", "ElevatorView", "ElevatorState", "Event", "PassengerRecord", "Summary"]
    for name, file, body in boxes:
        tree = ast.parse((ROOT / "elevator" / file).read_text(encoding="utf-8"))
        cls = next(node for node in ast.walk(tree) if isinstance(node, ast.ClassDef) and node.name == name)
        fields = {node.target.id for node in cls.body if isinstance(node, ast.AnnAssign)}
        methods = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
        shown = re.findall(r"<dt>(\w+)</dt>", body)
        if name == "Summary":  # min, max and average of each, as wait_min, total_average and so on
            assert all(f"{measure}_{kind}" in fields for measure in shown for kind in ("min", "max", "average")), name
        else:
            assert set(shown) <= fields, (name, set(shown) - fields)
        for method in re.findall(r"<code>(\w+)\(", body):  # simulate() runs step() on the elevator: it is the loop's, in simulation.py
            assert method in (methods if method != "simulate" else {"simulate"} & set(re.findall(r"^def (\w+)", (ROOT / "elevator" / "simulation.py")
                                                                                                     .read_text(encoding="utf-8"), re.M))), (name, method)
    values = {name: dict(re.findall(r"<dt>(\w+)</dt><dd>([^<]*)</dd>", body)) for name, _, body in boxes}
    with open(ROOT / "examples" / "jenny-passed-over.csv", encoding="utf-8") as f:
        rows = [(int(r["time"]), r["id"], int(r["source"]), int(r["dest"])) for r in csv.DictReader(f)]
    seen = []

    class Watching(LowestAddedTime):  # what the rule is given for Jenny's first call
        def assign(self, call, elevators, now):
            chosen = super().assign(call, elevators, now)
            seen.append((call, elevators, now, chosen))
            return chosen

    result = simulate(rows, Config(elevators=2, floors=10, capacity=4), Watching())
    call, elevators, now, chosen = next(entry for entry in seen if entry[0].passenger == "Jenny")
    assert values["Request"] == values["Call"] | {"time": "1"} == {"time": str(call.time), "passenger": call.passenger,
                                                                   "origin": str(call.origin), "destination": str(call.destination)} | {"time": "1"}
    assert values["Call"]["time"] == f"{call.time}, first call" and now == 1
    assert f"→ <b>{elevators[chosen].name}</b>" in section and elevators[0] == elevators[1].__class__(**{**vars(elevators[1]), "name": "E1"})  # E2: the same
    view = elevators[chosen]
    assert values["ElevatorView"] == {"floor": str(view.floor), "direction": view.direction.name.lower(),
                                      "onboard_destinations": ", ".join(map(str, view.onboard_destinations)), "waiting_calls": "none"} and not view.waiting_calls
    assert values["ElevatorState"] == {"floor": str(view.floor), "direction": view.direction.name.lower(),
                                       "onboard": f"{len(view.onboard_destinations)} people, to {set(view.onboard_destinations).pop()}", "waiting": "Jenny"}
    jenny = result.passengers["Jenny"]
    boarded = next(e for e in result.events if e.passenger == "Jenny" and e.kind == "boarded")
    assert values["Event"] == {"time": str(boarded.time), "passenger": "Jenny", "kind": "boarded", "elevator": boarded.elevator}
    assert values["PassengerRecord"] == {"first_call": str(jenny.first_call), "boarded": str(jenny.boarded), "arrived": str(jenny.arrived),
                                         "times_left_behind": str(jenny.times_left_behind)}
    assert (f"wait {jenny.boarded} − {jenny.first_call} = {jenny.wait}<br>total {jenny.arrived} − {jenny.first_call} = "
            f"{jenny.arrived - jenny.first_call}") in section and jenny.wait == 26
    # Fred, 21 Dec: the go-between shown. simulate() copies each elevator for the rule and puts the caller in the one it names.
    loop = (ROOT / "elevator" / "simulation.py").read_text(encoding="utf-8")
    assert "_view(elevators[i], config)" in loop and "chosen.waiting.append(request)" in loop
    for label in ("passes everything between them: the rule never touches an elevator", "<code>simulate()</code> adds Jenny to E1's waiting",
                  "<code>simulate()</code> copies it, read-only", "<code>step()</code> logs", "<code>step()</code> fills in",
                  "Each time step, <code>simulate()</code> runs <code>step(elevator)</code> on it"):
        assert label in section, label


def test_no_line_runs_across_a_diagram_or_chart_on_the_slides():
    # Fred, #201: "remove the horizontal line everywhere": the diagrams' floors and slide 8's values keep their numbers,
    # with no line across. A line whose two ends are at one height, written out or drawn by the slide's code, is one.
    assert [m.group(0) for m in re.finditer(r'<line[^>]*\by1="([^"]+)"[^>]*\by2="\1"[^>]*>', html())] == []


def test_cara_waits_as_a_count_on_slides_3_and_5_with_no_dot():
    # Fred, #201: "No need for dots", and "Replace with "▲1"": Cara, going up from floor 6, waits as "▲1" beside her name,
    # as the animation pages show people waiting (E2).
    assert html().count('▲1</text><text class="car-text" x="333" y="257">Cara → 9</text>') == 2
    assert 'class="lobby" cx=' not in html()  # her gold dot, waiting at floor 6 or arrived at 9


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

    played = {car: [int(f) for f in re.search(rf'elevator: "{car}", floors: \[([\d, ]+)\]', html()).group(1).split(", ")]
              for car in ("e1", "e2")}
    assert played == {"e1": route(3, [6, 9, 13]), "e2": route(1, [6, 9])}
    assert re.search(r"#stops \{[^}]*display: grid;[^}]*margin: 0;", html()), "the list of stops lost its layout"
    # Fred, 15 Dec: "isnt added time the additional time it would take to complete the run with for all the people? I dont
    # undersant why E2 adds 10?" The slide says what added time sums, as README 1.1 does: Cara's whole trip, plus the delay.
    shown = slide("Lowest Added Time: pick the elevator that adds the least time for everyone")
    assert ("Added time: how much longer everyone's trips add up to with Cara than without her: her whole trip, plus Anna and "
            "Ben's delay.") in shown
    cara = readme_part("### 1.1 Lowest Added Time")
    assert "added time 8 + 4 = 12" in cara and "added time 10 + 0 = 10" in cara
    assert "Added time: 8 + 4 = 12." in shown and "Added time: 10." in shown


def test_the_dial_slide_sums_caras_example_at_weights_0_1_and_2():
    # Fred, 15 Dec (#182): "Cara's time only matter (the parameter is 0), it matters equally (the parameter is 1) or it
    # matters much less (the parameter is 2)". Her 8 and 10 and Anna and Ben's 4 are README 4.3's, as are the arrivals.
    readme = readme_part("### 4.3 Fairness vs efficiency: the fairness weight")
    assert "| 0 | 8 + 0 × 4 = 8 | 10 | E1 |" in readme and "| 1 (default) | 8 + 1 × 4 = 12 | 10 | E2 |" in readme
    arrives = {elevator: re.search(rf"At weight {w}, Cara arrives at step (\d+) and Anna and Ben at step (\d+)\.", readme).groups()
               for elevator, w in (("E1", 0), ("E2", 1))}
    shown = slide("The dial: how much does the others' delay count?")
    assert "added time = Cara's time + weight × Anna and Ben's delay" in shown
    cards = re.findall(r"Weight (\d): [^E]*E1: 8 \+ \1 × 4 = (\d+) E2: 10 \+ \1 × 0 = (\d+) Cara gets (E\d)\. "
                       r"Cara arrives at step (\d+), Anna and Ben at step (\d+)\.", shown)
    assert [c[0] for c in cards] == ["0", "1", "2"]
    for weight, e1, e2, gets, cara, anna_and_ben in cards:
        assert (int(e1), int(e2)) == (8 + int(weight) * 4, 10), weight
        assert gets == ("E1" if int(e1) < int(e2) else "E2"), weight
        assert (cara, anna_and_ben) == arrives[gets], weight


def test_parts_3_to_5_state_the_figures_of_the_readme_and_the_rules_file():
    # Fred, 15 Dec (#182): the dial over whole days and Jenny in part 3, her fix in part 4, the sky lobby in part 5.
    weights = readme_part("### 4.3 Fairness vs efficiency: the fairness weight")
    heavy, usual = (float(f) for f in re.search(r"At weight 8, the morning average total time is ([\d.]+) time steps, against ([\d.]+) "
                                                 r"at weight 1", weights).groups())
    # Fred, 15 Dec (#189): "bring some graphs that show the study on the weight"; three measures; one slide, notes on the charts.
    chart = (ROOT / "docs" / "figures" / "weight-tradeoff.svg").read_text(encoding="utf-8")
    assert re.findall(r'<div class="line-charts" data-x="([^"]*)" data-x-label="weight \{x\}" data-default="1">', html()) == [",".join(WEIGHTS)]  # once, for the two charts
    drawn = {measure: (json.loads(data), json.loads(notes)) for measure, data, notes in re.findall(
        r'<svg data-measure="([^"]+)" data-series=\'([^\']+)\' data-notes=\'([^\']+)\'', html())}
    # Fred, 16 Dec: "remove the Worst Wait graph so that we can show the two other graphs a bit bigger".
    assert sorted(drawn) == ["average total", "p95"]
    for measure, label in (("average total", "average total"), ("p95", "mean per-run P95 wait")):
        for pattern in ("Morning", "Evening", "Lunchtime"):
            stated = [float(re.search(rf"{pattern}, weight {re.escape(w)}: {label} ([\d.]+)<", chart).group(1)) for w in WEIGHTS]
            assert drawn[measure][0][pattern] == stated, f"{measure}, {pattern}"
    notes = {measure: [n["text"] for n in drawn[measure][1]] for measure in drawn}
    assert ("On all three patterns, the lowest average total time and the lowest 95th percentile wait are both at a weight from 0.25 "
            "to 2, and in that range the average total time moves by less than 2 time steps") in weights
    assert notes["average total"] == ["moves less than 2 steps", f"morning: {round(100 * (heavy / usual - 1))}% slower"]
    assert [(n["kind"], n.get("series"), n.get("x"), n.get("from"), n.get("to")) for m in ("average total", "p95") for n in drawn[m][1]] == [
        ("band", None, None, "0.25", "2"), ("point", "Morning", "8", None, None), ("band", None, None, "0.25", "2")]  # README 4.3: morning
    assert notes["p95"] == ["lowest from 0.25 to 2"]
    assert re.findall(r'<figcaption><span class="muted">(\w+)</span> ([^<]+)</figcaption>', html()) == [
        ("Efficiency", "Average total time"), ("Fairness", "95th percentile wait")]  # README 4.3's two sides
    assert "the same 10 random runs for each pattern" in readme_part("## 4. Results")
    assert "10 rushes each · weights evenly spaced, not to scale · time steps" in plain(html())
    shown = slide("A middle weight is best for both: the average and the 95th percentile")
    # Fred, 16 Dec: "Don't these graphs show that efficiency and fairness are basically ensured by the same weight of 1. There is
    # not really a trade off is there?" He chose to retitle the slide; the intro is checked against the charts' figures below.
    assert "Weight 0 makes both worse in the evening and at lunchtime, and weight 4 or more in every rush; from 0.25 to 2, both stay near their lowest." in shown
    # Fred, 16 Dec: "put again the formula so that it is fresh in people's mind. It should be on top of the slide".
    # Then: "should not used names from the previous example, but general variable names. And use capital letters."
    assert shown.index("Added Time = New Passenger's Time + Weight × Others' Delay") < shown.index("Weight 0 makes both worse")
    # Then: "Change the conclusion of the slide so that we speak about the slowest in 20 instead of worst wait": he chose
    # "Equal weight, close to best". Checked on the charts' figures: at weight 1, each rush within 2 steps of its lowest on both.
    assert ("Weight 1 stays my choice: everyone's time counts the same, and in every rush the 95th percentile wait and the average total "
            "time both stay within about 2 steps of their lowest.") in shown
    for measure in ("average total", "p95"):
        for pattern, figures in drawn[measure][0].items():
            assert figures[WEIGHTS.index("1")] - min(figures) <= 2.05, (measure, pattern)
    # The intro: weight 0 worse in the evening and at lunchtime, 4 or more worse in every rush, than anywhere from 0.25 to 2.
    for measure in ("average total", "p95"):
        for pattern, figures in drawn[measure][0].items():
            middle = figures[WEIGHTS.index("0.25"):WEIGHTS.index("2") + 1]
            assert min(figures[WEIGHTS.index("4"):]) > max(middle), (measure, pattern)
            if pattern != "Morning":
                assert figures[WEIGHTS.index("0")] > max(middle), (measure, pattern)
    assert re.findall(r"<h3>Weight ([\d.]+):", html()) == ["0", "1", "2"]  # the dial slide's: slide 8 shows the experiment as charts
    # Fred, 15 Dec: "make sure that we actually resurface exactly what we tried and studied": README 4.4's runs and result.
    sky = readme_part("### 4.4 Express elevators and a sky lobby")
    assert "33–38% slower with 3 elevators" in sky and "12–18% with 6" in sky
    assert "Lowest Added Time, the standard set-up with 3 and with 6 elevators" in sky and "a third of the elevators each" in sky
    assert len(re.findall(r"^\| (?:Morning|Evening|Lunchtime) \| [36] \|", sky, re.M)) == 6  # every pattern, 3 and 6 elevators
    shown = slide("A bonus, tried in one layout: the sky lobby")
    assert "Tried with 3 and with 6 elevators, in all three rushes, 10 rushes each, under Lowest Added Time." in shown
    assert "First result: slower in every case: 33–38% with 3 elevators, 12–18% with 6." in shown
    assert "the average total time is 33–38% higher" in sky and "The chart shows waits only; the result counts whole trips, wait and ride." in shown


def test_the_how_it_works_slide_gives_the_time_step_and_the_three_rules_that_can_be_swapped():
    # #225: a time step's three parts (README 1, and 3.1 for the log), then what stays the same whichever rule picks the elevator.
    section = re.search(rf"<h2>{re.escape(HOW)}</h2>(.*?)</section>", html(), re.S).group(1)
    assert re.findall(r'<b class="n">(\d)</b>.*?<p class="big">(.*?)</p>', section) == [
        ("1", "Each new call is given an elevator at once."), ("2", "Each elevator moves one floor, stops at one, or waits."),
        ("3", "Every elevator's floor is recorded.")]
    shown = slide(HOW)
    assert "Next time step, until everyone has arrived" in shown
    assert "The scheduler, the rule that picks the elevator, is a separate piece: swap it, and the rest stays the same." in shown
    readme = readme_as_read()
    for words in ("Each call made at this time step goes to one elevator straight away", "it moves one floor, or stops at a floor",
                  "or stays where it is when idle", "one row per time step from 0, with every elevator's floor",
                  "is simulated one time step at a time until everyone has arrived"):
        assert words in readme, words
    # Each rule named on the slide, in its own colour (E16), run on Cara's example by that name: only the rule changes, and the
    # choice with it. In order, her call at step 4 is assigned, then both elevators move, then their floors are recorded.
    rules = re.findall(r'<span data-scheduler="([^"]+)">([^<]+)</span>', section)
    assert rules == [(name, name) for name in ("Lowest Added Time", "Nearest Car", "Round Robin")]
    assert "Out the chosen elevator's number, by one of three rules:" in shown
    assert ".picks span { background: var(--scheduler);" in html()
    calls, picked = [(1, "Anna", 1, 13), (1, "Ben", 1, 13), (4, "Cara", 6, 9)], {}
    for name, _ in rules:
        run = simulate(calls, Config(elevators=2, floors=13), name.lower().replace(" ", "-"))
        picked[name] = run.passengers["Cara"].elevator
        if name == "Lowest Added Time":
            assert run.positions[4] == (3, 1) and run.positions[5] == (4, 2)
            assert [e.time for e in run.events if (e.passenger, e.kind) == ("Cara", "assigned")] == [4]
    assert picked["Lowest Added Time"] == "E2" and picked["Nearest Car"] == "E1"


def test_the_how_it_works_slide_names_the_file_and_the_function_behind_each_part():
    # #234: Fred, 17 Dec: "we should root this a bit more in the code itself". Each file opens on GitHub, beside the slides.
    section = re.search(rf"<h2>{re.escape(HOW)}</h2>(.*?)</section>", html(), re.S).group(1)
    shown, readme = slide(HOW), readme_as_read()
    links = re.findall(r'<a href="https://github\.com/freddubar/elevator-simulation/(blob/main/elevator/|tree/main/)([^"]+)" target="_blank"><code[^>]*>([^<]+)</code></a>', section)
    assert len(links) == section.count("<a ") and all(name == (file if "blob" in folder else f"{file}/") for folder, file, name in links)
    engine = {path.name for path in (ROOT / "elevator").glob("[!_]*.py")}
    assert {name for _, _, name in links} == engine | {"elevator/", "elevator_tools/"}  # every file of the rules engine, and the two folders

    # The loop, then its three parts: the file beside each function holds it, taking what the slide shows, in that order.
    parts = re.findall(r'<b class="n">\d</b><a [^>]*><code>([^<]+)</code></a></div>.*?<code class="small">([^<]+)</code>', section, re.S)
    assert parts == [("schedulers.py", "assign(call, elevators, now)"), ("sweep.py", "step(elevator, t, …)"), ("simulation.py", "positions.append(…)")]
    assert "simulate(rows, config, scheduler) in simulation.py runs the loop:" in shown
    # Fred, 20 Dec: "what is the assign function taking as parameters? This is not clear": what goes in and comes out,
    # each part what model.py gives a scheduler (Call; ElevatorView: floor, direction, onboard destinations, waiting calls).
    # He chose the details for a backup slide; here a short line, joined to the one on the three rules for room.
    # Fred, 21 Dec: what comes out, to read out as it stands: a number, which simulate() turns into a place in that elevator's waiting list.
    assert ("assign(call, elevators, now) Out the chosen elevator's number, by one of three rules: Lowest Added Time Nearest Car Round Robin "
            "Then simulate() adds the call to that elevator's waiting list") in shown
    assert "chosen = elevators[offered[scheduler.assign(" in (ROOT / "elevator" / "simulation.py").read_text(encoding="utf-8")
    assert "chosen.waiting.append(request)" in (ROOT / "elevator" / "simulation.py").read_text(encoding="utf-8")
    model = (ROOT / "elevator" / "model.py").read_text(encoding="utf-8")
    assert all(f"    {field}:" in model for field in ("passenger", "origin", "destination", "floor", "direction", "onboard_destinations", "waiting_calls"))
    assert "def assign(self, call: Call, elevators: Sequence[ElevatorView], now: int) -> int:" in (ROOT / "elevator" / "schedulers.py").read_text(encoding="utf-8")
    code = {file: (ROOT / "elevator" / file).read_text(encoding="utf-8") for file in engine}
    for file, function in [("simulation.py", "simulate(rows, config, scheduler)"), *parts[:2]]:
        name, given = re.fullmatch(r"(\w+)\((.*?)(?:, …)?\)", function).groups()
        takes = [[arg.arg for arg in node.args.args if arg.arg != "self"] for node in ast.walk(ast.parse(code[file]))
                 if isinstance(node, ast.FunctionDef) and node.name == name]
        assert takes and all(", ".join(args[:given.count(",") + 1]) == given for args in takes), function
    assert "positions.append(" in code["simulation.py"]

    # What the second and third cards say, on one elevator with room for one: at floor 3 Anna gets off and Ben gets on; Cara doesn't
    # fit and calls again; Dan called before Ben, but is going the other way. (Earliest call first: B9, in tests/test_simulation.py.)
    assert ("step(elevator, t, …) Does one floor on, while it has "
            "stops ahead; or a stop: off first, then on, earliest call first Out anyone who must call again: left behind, or changing "
            "at the sky lobby") in shown
    assert "return left_behind + changing" in code["sweep.py"]  # what step() gives back: the Out line
    run = simulate([(0, "Anna", 1, 3), (1, "Dan", 3, 1), (1, "Ben", 3, 5), (2, "Cara", 3, 5)], Config(elevators=1, floors=5, capacity=1))
    assert [(e.passenger, e.kind) for e in run.events if e.time == 4] == [
        ("Anna", "arrived"), ("Ben", "boarded"), ("Cara", "left_behind"), ("Cara", "assigned")]
    floors = [floor for floor, in run.positions]
    assert floors[:8] == [1, 1, 2, 3, 3, 4, 5, 5]  # one row per time step: a stop at 1, two floors up, the stop at 3, up to 5, a stop
    assert "One row per time step: the log the brief asks for. At the end, the min, max and average times are worked out here too." in shown
    totals = [passenger.total for passenger in run.passengers.values()]
    assert (run.summary.total_min, run.summary.total_max, run.summary.total_average) == (min(totals), max(totals), sum(totals) / 4)
    assert "def _summarize(" in code["simulation.py"]

    # Lowest Added Time moves its copy with the file that moves the elevators (docs/design.md).
    assert "Lowest Added Time plays each route forward with this same sweep.py, on a copy" in shown
    design = (ROOT / "docs" / "design.md").read_text(encoding="utf-8")
    assert "it replays the route with `sweep.py`, the same movement rules the simulation uses" in design
    assert "moving a copy of that elevator by the simulation's own rules" in readme
    assert all("from elevator.sweep import" in code[file] for file in ("simulation.py", "schedulers.py"))

    # The files around the loop, in the words of the README's picture (3.5).
    for line in ("traffic.py makes random people", "inputs.py checks every row, skips a bad one", "model.py the records they pass around",
                 "elevator_tools/ outside the engine: command line, charts, animations"):
        assert line in shown, line
    for words in ("traffic.py makes random people from a seed", "inputs.py checks every row and skips a bad one", "model.py holds the records they pass around",
                  "`elevator_tools/` holds everything that uses the engine without changing its rules: the command line"):
        assert words in readme, words
    lines = re.search(r"`elevator/` is the rules engine: (\d+) lines of Python in all", readme).group(1)
    assert f"The rules engine, elevator/: {lines} lines of Python, nothing else to install" in shown
    assert "the simulation uses the standard library only" in readme


def test_the_checking_slide_tells_the_briefs_must_haves_from_the_nice_to_haves():
    # Fred, 17 Dec (#224): "The bonuses mentioned in the brief are not asks! In slide 10 we want to concentrate on what was a
    # "must have" vs "nice to have"" (slide 11 from #225, 12 since #241). README 8 has a row per point of the brief, its bonus and optional
    # ones named so.
    answered = re.findall(r"^\| (✅|⚠️|❌) \| (.+?) \|", readme_part("## 8. What the brief asked, and where it's answered"), re.M)
    optional = [(mark, point) for mark, point in answered if point.startswith(("Bonus: ", "Optional: "))]
    must = [(mark, point) for mark, point in answered if (mark, point) not in optional]
    done, partly = ([point for mark, point in must if mark == m] for m in ("✅", "⚠️"))
    assert len(done) + len(partly) == len(must) and len(partly) == 1
    shown = slide(CHECKED)
    assert f"Must have: {len(done)} of {len(must)} done, {len(partly)} partly" in shown
    assert "with 2 or more elevators got everyone on board in every case tested, but nothing proves it for every building" in partly[0]

    # The brief's three goals and its rules are on the slide, a line each, in README 8's words "asked for" -> the slide's; the six
    # others are left to README 8 (Fred, 18 Dec: "remove from the slide. As long as I can go back to the README.md i am good"). Fred, 17 Dec (#233): "The goals need to
    # be expressed simpler and in the terms of the brief and the README.md."
    goals = {"Every passenger is served eventually": ("~", "Serve everyone eventually", "Once calls stop: always.<br>While calls keep coming: "
                                                      "yes in every test with 2+ elevators, but not proven for every building."),
             "Total time per passenger": ("✓", "Keep wait + travel time low", "Lowest average in all 150 rushes (slide 6)"),
             "Each elevator's capacity and direction respected": ("✓", "Respect capacity and direction", "No elevator too full, no ride the wrong way")}
    rules = {"Destination dispatch": ("✓", "Assign an elevator at once", "In the same time step as the call"),
             "No looking ahead": ("✓", "Never look ahead", "The scheduler sees only calls already made"),
             "Time in steps": ("✓", "Go one time step at a time", "An elevator moves one floor at most"),
             "Summary statistics": ("✓", "Report min, max and average", "Of the wait and total (wait + travel) times")}
    also = ("A scheduler of my choice", "A function that takes a list of requests",
            "The number of elevators, the number of floors and the capacity can be set", "A log file of every elevator's position",
            "A public GitHub repository", "A README with how to run it")
    places = [*goals, *rules, *also]
    assert len(places) == len(must) and all(sum(point.startswith(place) for _, point in must) == 1 for place in places)
    card = re.search(r"<h3>Must have.*?<p><b>How it's checked", html(), re.S).group(0)
    assert re.findall(r'<tr class="part"><td colspan="3">(.*?)</td></tr>', card) == [
        "The brief's three goals, with Lowest Added Time", "The brief's rules for the simulation"]
    assert re.findall(r"<tr><td[^>]*>(.*?)</td><th>(.*?)</th><td>(.*?)</td></tr>", card) == [*goals.values(), *rules.values()]
    assert '<td class="lobby">~</td><th>Serve everyone eventually' in card and '<span class="lobby">1 partly</span>' in card  # amber, not green
    assert "Also done" not in shown

    # The goals are README 1.3's; the total time rests on README 8, the rest on docs/checks.md 5.1's criteria, each passed there.
    meets = readme_part("### 1.3 How Lowest Added Time meets the brief")
    for goal in ("Minimise each passenger's total time", "Honour capacity and direction", "Never look ahead", "Serve every passenger eventually"):
        assert f"**{goal}**" in meets
    assert "once new calls stop, everyone is served, under every scheduler" in meets and "seeing only the calls made so far" in meets
    assert "It is fastest in all 30 runs, and in all 150" in readme_part("### 4.1 The three schedulers compared")
    assert "Lowest Added Time has the lowest average total time in all 30 runs" in readme_part("## 8. What the brief asked, and where it's answered")
    assert STORY.index(RESULTS) + 1 == 6
    assert STORY.index("Lowest Added Time: pick the elevator that adds the least time for everyone") + 1 == 3
    checks = readme_part("## 5.1 The brief's rules: they must hold in every run", page="docs/checks.md")
    criteria = {row.split("|")[1]: (row.split("|")[2], row.split("|")[4]) for row in checks.splitlines() if row.startswith("| **")}
    for criterion, checked_by in (
            ("No elevator carries more than its capacity", "after every stop"),
            ("Direction", "the elevator only moves toward the floor where the passenger gets off"),
            ("An elevator assigned straight away; the destination cannot change", "reaches the scheduler at the time step of their request"),
            ("Never looks ahead", "is never shown a call before its time"),
            ("One time step at a time, with a positions log row for every step from 0", "elevators move at most one floor per step"),
            ("Summary: min, max and average wait and total times", "matches each passenger's own times")):
        stated, outcome = next(cells for name, cells in criteria.items() if f"**{criterion}" in name)
        assert checked_by in stated and outcome.strip() == "✅", criterion
    assert "one of 150 small buildings the computer makes up" in checks
    assert ("How it's checked: wait + travel time by comparing schedulers; the other rows by tests, mostly on 150 small random "
            "buildings, at every code change.") in shown
    assert "its measure, total time per passenger, is compared, not passed or failed" in readme_part("## 5. How the results are checked")
    assert "Every random run: everyone arrives." in next(cells[0] for name, cells in criteria.items() if "Every passenger is served" in name)
    assert "GitHub runs every test on every push" in readme_part("## 5. How the results are checked")

    # Nice to have: off the slide since 19 Dec (Fred: "Remove the section \"Nice to have and built\" so that we get more space").
    assert [point for mark, point in optional if mark == "✅"] == [
        "Bonus: a Round Robin scheduler", "Bonus: a Nearest Car scheduler", "Bonus: express elevators that skip floors",
        "Bonus: fairness versus efficiency", "Optional: visualizations or statistics for the presentation"]
    assert [point for mark, point in optional if mark == "❌"] == ["Bonus: a zone-based scheduler"] and "zone" not in shown and "Nice to have" not in shown
    assert [STORY.index(title) + 1 for title in ("Two simpler rules, then all three on the same morning", TRADE_OFF,
            "A middle weight is best for both: the average and the 95th percentile", "A bonus, tried in one layout: the sky lobby")] == [5, 7, 8, 15]

    # A test seen to fail: docs/checks.md 5.3's last criterion, on the capacity line, broken and seen red for #182 and #222.
    assert "was checked by breaking the code on purpose" in readme_part("## 5.3 My own criteria", page="docs/checks.md")
    # Fred, 18 Dec: "worded differently so that I understand it better and the audience too"; real traffic moved to slide 15.
    assert ("Do the tests catch mistakes? I broke the code on purpose so a full elevator let one more person on, and the tests failed, "
            "as they should.") in shown
    assert "real traffic" not in shown.lower()


def test_the_rules_slide_counts_the_rules_by_who_settled_them_with_examples_of_each():
    rules = {code: (text, who.strip()) for code, text, who in re.findall(
        r'^\| ([A-Z]\d+) \| <a id="[a-z]\d+"></a>([^|]*)\|([^|]*)\|', (ROOT / "docs" / "assumptions.md").read_text(encoding="utf-8"), re.M)}

    def group(code):  # #222: a rule the brief requires, even in part, counts as the brief's; then Fred's, then the defaults
        return next(who for who in ("Brief", "Fred", "Default") if who in rules[code][1])

    counts = Counter(map(group, rules))
    assert RULES.startswith(f"{len(rules)} written rules")
    cards = re.findall(r'<div class="card who" data-who="(\w+)"><h3><b>(\d+)</b> ([^<]+)</h3><ul>(.*?)</ul></div>', html(), re.S)
    assert [(who, int(count), label) for who, count, label, _ in cards] == [
        ("Brief", counts["Brief"], "the brief requires, in whole or in part"), ("Fred", counts["Fred"], "settled by me"),
        ("Default", counts["Default"], "defaults the assistant chose, open to change")]
    # Fred, 16 Dec: "give more exampls for each of the cases". Each example: the rule it is, and that rule's own words.
    examples = {
        "A3": ("Moving one floor takes 1 time unit", "One floor takes one time step."),
        "B1": ("assigned to one elevator the moment they make a request", "You're given an elevator the moment you call."),
        "B4": ("Passengers can't change their destination", "You can't change your destination."),
        # Fred, 16 Dec: "I dont think the elevator sweep is decided by the AI, isn't it part of the brief?"
        "C3": ("keeps going in its direction while it has stops ahead", "“Direction logic”: here, an elevator keeps going one way while it has stops ahead."),
        "A6": ("never reads requests with a time later than the current step", "No call is read before its time."),
        "D3": ("one row per time step from 0, the floor of each elevator", "Every elevator's floor is logged at every step."),
        "A4": ("Everyone getting off or on at that floor does so within that one unit", "A stop takes one time step, however many get on or off."),
        "B8": ("wait and total time are counted from their first call", "Left behind? Your wait still counts from your first call."),
        "B9": ("the people who have waited longest (earliest first call) board first", "Not enough room? Whoever has waited longest gets on first."),
        "C4": ("An elevator with nobody inside and nobody assigned stays where it is", "An empty elevator with no calls stays put."),
        "C5": ("weighs the new passenger's time and the delay to others equally (1:1) by default", "Everyone's time counts the same (weight 1)."),
        "C12": ("Lowest Added Time does not overbook", "No overbooking (slide 10)."),
        "C9": ("Ties go to the lower number (E1 first)", "In a tie, the lower number gets the call: E1 before E2."),
        "C7": ("may assign a call to an elevator that is full right now, since people may get off before it reaches the passenger",
               "A full elevator can still be given a call: people may get off first."),
        "B11": ("Calls made again are assigned before first calls made in that step", "People left behind are given an elevator before new callers."),
        "D8": ("Input rows are put in time order before the run", "Calls listed out of order are sorted by time."),
        "F1": ("Each figure in a table is the average over those runs", "Experiments average 10 runs."),
        "A7": ("the elevator is idle or heading the passenger's way, the elevator stops during t→t+1 to board them", "An idle elevator at your floor opens at once."),
    }
    listed = [(who, plain(item).strip()) for who, _, _, items in cards for item in re.findall(r"<li>(.*?)</li>", items)]
    assert listed == [(group(code), words) for code, (_, words) in examples.items()]
    for code, (says, _) in examples.items():
        assert says in rules[code][0], code
    assert "seeds 1 to `--seeds` (default 10)" in rules["F1"][0]
    # The time spent is in the README only: Fred, 17 Dec, took the line off this slide.
    spent = readme_part("## 6. Time spent")
    total, project, deck = re.search(
        r"About (\d+) hours of my own time over 7 to 16 December 2026: about (\d+) on the project and (\d+) on the slides", spent).groups()
    assert int(total) == int(project) + int(deck)
    assert (f"{counts['Brief']} of the {len(rules)} rules come from the brief, in whole or in part; I settled {counts['Fred']} of the others, and "
            f"{counts['Default']} are defaults the assistant chose, open to change") in spent


def test_the_next_steps_slide_lists_the_readmes_limits_and_changes():
    # Fred, 17 Dec (#224): "can be reworked for readability. I tend to prefer bullet points": two blocks, both bullets.
    section = re.search(r"<h2>What I'd try next</h2>(.*?)</section>", html(), re.S).group(1)
    blocks = {title: [plain(item).strip() for item in re.findall(r"<li>(.*?)</li>", items, re.S)]
              for title, items in re.findall(r"<h3>(.*?)</h3>(.*?)</ul>", section, re.S)}
    left_out = readme_part("### 2.1 Simplifications: what the model leaves out")
    assert blocks["What the model leaves out"] == ["Elevators speeding up and slowing down", "Boarding time: ten people get on as fast as one", "Breakdowns",
                                                   "Sudden groups: a train arrives and 40 people call at once (our rushes spread the calls out)",
                                                   "Real traffic: every person in the runs is made up by the program"]
    steps = readme_part("## 7. Next steps")
    assert blocks["Changes to try, so elevators come back sooner"] == [
        "Keep them spread out: elevators bunch up like buses on a route, leaving long gaps.",
        "Bands of floors: each elevator serves one band and floor 1. It's the brief's zone-based idea.",
        "Rush mode: in a rush, empty elevators go straight back to floor 1.",
        "Call history: send empty elevators to the floors most likely to call next, judged from the last few minutes' calls. A trial cut the average total time by about 5 steps."]
    # Fred, 19 Dec: call history "to improve the average time and send the elevator where its most likely to be called"; README 7's line.
    assert ("remember where people called from in the last few minutes, send idle elevators toward those floors" in steps
            and "A trial version shortened Lowest Added Time's average total by about 5 time steps." in steps)
    assert "Each is kept only if it beats Lowest Added Time on runs it has never seen." in plain(section)
    for source, words in (
            (left_out, "A real elevator speeds up and slows down"), (left_out, "boarding ten people takes longer than boarding one"),
            (left_out, "elevators never break down"), (readme_part("### 4.1 The three schedulers compared"), "No. The traffic is generated"), (left_out, "calls are spread at random over the period, not in bursts when a train arrives or a meeting ends"),
            (steps, "elevators bunch up like buses on a route, leaving long gaps"),
            (steps, "**A zone-based scheduler**: split the building into bands of floors, each elevator serving one band and floor 1"),
            (steps, "sending each elevator that empties straight back to floor 1"),
            (steps, "waiting for an elevator to come back from somewhere else"),
            (steps, "never used for tuning, and kept only if it beats Lowest Added Time there")):
        assert words in source, words
    # Fred, 17 Dec (#228): the optimizer is "part of the slides we keep as a backup".
    assert len(blocks) == 2 and "optimizer" not in section


class PlanGiven(LowestAddedTime):
    """Lowest Added Time, except for the passengers whose elevator is given here."""

    def __init__(self, given: dict[str, str]) -> None:
        super().__init__()
        self.given = given

    def assign(self, call, elevators, now):
        return int(self.given[call.passenger][1:]) - 1 if call.passenger in self.given else super().assign(call, elevators, now)


def anna_and_ben(given: dict[str, str], anna_calls: int = 30, ben_calls: int = 31):
    """docs/optimizer.md's example run in the simulation: Anna's and Ben's records, each in the elevator given, if any."""
    calls = [(0, "earlier", 1, 10), (anna_calls, "Anna", 5, 8), (ben_calls, "Ben", 1, 8)]
    run = simulate(calls, Config(elevators=2, floors=10), PlanGiven(given)).passengers
    assert run["earlier"].elevator == "E1" and run["earlier"].arrived < 30  # both idle when Anna calls
    return run["Anna"], run["Ben"]


def test_the_backup_slide_on_the_optimizer_shows_the_four_plans_of_the_pages_example():
    # Fred, 17 Dec (#228): "We should explain a bit better this optimizer", "with the Ann and Ben example" (Anna, as on slide 3).
    page, shown = readme_as_read("docs/optimizer.md"), slide(BACKUP[0])
    assert ("A building of 10 floors with 2 elevators, both idle: E1 at floor 10, where it took an earlier passenger, and E2 at floor 1. "
            "Anna calls at floor 5, going to floor 8. One time step later Ben calls at floor 1, also going to floor 8.") in page
    times = {(a, b): [passenger.total for passenger in anna_and_ben({"Anna": a, "Ben": b})] for a, b in product(("E1", "E2"), repeat=2)}
    totals = {plan: sum(both) for plan, both in times.items()}
    table = [(*plan, f"{anna} + {ben} = {anna + ben}") for plan, (anna, ben) in times.items()]
    assert re.findall(r"^\| (E\d) \| (E\d) \| ([\d+= ]+) \|$", page, re.M) == table
    rows = re.findall(r"<tr([^>]*)><td>(E\d)</td><td>(E\d)</td><td>([\d+= ]+)</td><td>(.*?)</td></tr>", html())
    assert [(anna, ben, sums) for _, anna, ben, sums, _ in rows] == table

    # Anna is given E2, the quicker for her, and keeps it (B1): the best of the four plans is gone, the better of the two left taken.
    anna, ben = anna_and_ben({})
    taken, best = (anna.elevator, ben.elevator), min(totals, key=totals.get)
    assert taken == ("E2", "E1") and best == ("E1", "E2")
    assert totals[taken] == min(total for (first, _), total in totals.items() if first == "E2")
    assert [(kind, note) for kind, *_, note in rows] == [
        (' class="gone"', "gone: Anna keeps E2"), (' class="gone"', "the best, but gone too"), (' class="taken"', "taken"), ("", "E2 takes Anna up first")]
    assert ".plans-table .gone { color: #9aa6b8; } .plans-table .taken { color: #4fd1c5;" in html()  # grey and teal (E17)
    quicker, slower = times[taken][0], times[best][0]
    assert (f"When Anna calls, E2 gets her there in {quicker} time steps and E1 in {slower}, so Lowest Added Time gives her E2, and she keeps it. "
            f"When Ben calls, the best of the 4 plans ({totals[best]}) is gone. Of the 2 left, Lowest Added Time takes the shorter, "
            f"{totals[taken]}, and so would an optimizer choosing elevators.") in page
    assert (f"Anna calls first. E2 gets her there in {quicker} time steps, E1 in {slower}: she is told E2, and keeps it. "
            "One step later, Ben calls.") in shown
    assert f"Two plans are left. Lowest Added Time tries both and takes {totals[taken]}. An optimizer would too." in shown
    assert "a waiting passenger keeps the elevator they were given until it comes" in readme_as_read()

    # What an optimizer is, and what it would take to do better.
    assert "it works out the best plan for everyone waiting, not only the new caller" in page
    assert ("An optimizer finds the best plan for everyone waiting: who rides which elevator, for the shortest total time. "
            f"With 2 people and 2 elevators, there are {2 ** 2} plans.") in shown
    later = min(sum(p.total for p in anna_and_ben({"Anna": a, "Ben": b}, anna_calls=31)) + 1 for a, b in totals)  # her wait from step 30
    assert f"**Knowing at Anna's call that Ben is about to call**: {totals[best]}. The brief rules out looking ahead." in page
    assert f"**Telling Anna her elevator only when Ben calls**: {later}. The brief assigns each call at once." in page
    together = {(a, b): sum(p.total for p in anna_and_ben({"Anna": a, "Ben": b}, ben_calls=30)) for a, b in totals}
    one_by_one = sum(p.total for p in anna_and_ben({}, ben_calls=30))
    assert (f"Had Ben called in the same time step as Anna, Lowest Added Time, which places one call at a time, would take {one_by_one}, and the best plan "
            f"{min(together.values())}.") in page
    assert "It could do better by knowing the next calls, or by telling people later: the brief rules out both." in shown
    assert "Or by moving people to another elevator, or changing the order of stops: both on my list to try." in shown
    assert all(f"- **{change}**" in readme_part("## 7. Next steps") for change in ("Reassignment before pickup", "Stops in any order"))


def test_the_backup_slide_on_the_optimizer_draws_the_example_as_anna_calls():
    # E17: each elevator and each caller beside their floor's number, the two elevators idle.
    drawing = re.search(r'<svg class="diagram simple plans".*?</svg>', html(), re.S).group(0)
    floor_at = {int(y): int(floor) for y, floor in re.findall(r'<text x="[08]" y="(\d+)">(\d+)</text>', drawing)}
    assert sorted(floor_at.values()) == [1, 5, 8, 10]
    names = dict(re.findall(r'<text x="(\d+)" y="332">(E\d)</text>', drawing))
    cars = re.findall(r'<rect class="car" x="(\d+)" y="(\d+)" width="30" height="30" rx="4"/><text class="count" x="\d+" y="\d+">(\d)</text>', drawing)
    assert {names[str(int(x) + 6)]: (floor_at[int(y) + 19], inside) for x, y, inside in cars} == {"E1": (10, "0"), "E2": (1, "0")}
    assert {who: floor_at[int(y) - 1] for y, who in re.findall(r'y="(\d+)">(\w+) → 8</text>', drawing)} == {"Anna": 5, "Ben": 1}
    assert ">one step later</text>" in drawing
    assert "E1 is idle at floor 10, E2 is idle at floor 1; Anna calls at floor 5 for floor 8, then one step later Ben at floor 1 for floor 8" in drawing


def test_the_watch_it_slide_shows_the_room_version_of_the_morning_the_site_publishes():
    # Fred, 15 Dec (#182): "super super clear", "very tight"; #187: "B: whole morning + chart", all three: the room version
    # (E16), frozen at the start of the morning until a click.
    frames = re.findall(r'<iframe data-src="([^"]+)"', html())
    assert frames[0] == "../room/?room&amp;pace=10&amp;t=0" and len(frames) == 3  # #187: the whole morning, from its start, all three rules
    pages = (ROOT / ".github" / "workflows" / "pages.yml").read_text()
    assert "python -m elevator compare --pattern morning --out-dir build-site/room" in pages
    assert "mkdir -p _site/room && cp build-site/room/compare.html _site/room/index.html" in pages
    # Each scheduler keeps one colour: its waiting bar on the results slide is its name and line in the room version.
    colours = dict(re.findall(r'"([A-Z][a-z]+(?: [A-Z][a-z]+)+)": "(#[0-9a-f]{6})"', re.search(
        r"const RULE_COLOURS = \{[^}]*\}", (ROOT / "elevator_tools" / "animation_page.html").read_text(encoding="utf-8")).group(0)))
    slides = dict(re.findall(r'\[data-scheduler="([\w ]+)"\] \{ --scheduler: (#[0-9a-f]{6}); \}', html()))
    assert slides == colours == {"Lowest Added Time": "#4fd1c5", "Nearest Car": "#e5c07b", "Round Robin": "#9aa6b8"}
    assert ".bar .wait { background: var(--scheduler);" in html()  # the results slide's waiting bars (slide 7's: its own test)


def test_the_sky_lobby_slide_plays_slide_5s_morning_live_without_and_with_a_sky_lobby():
    # Fred, 16 Dec: "slide 13 should show an animation of the sky lobby" (slide 12 from #222 to #225). The page beside its lines, as on slide 10 (#211).
    frames = re.findall(r'<iframe data-src="([^"]+)"', html())
    assert frames[2] == "../sky-lobby-3/?room&amp;pace=10&amp;t=0"
    section = re.search(r"<h2>A bonus, tried in one layout: the sky lobby</h2>(.*?)</section>", html(), re.S).group(1)
    assert re.search(r'<div class="live-side">\s*<div class="frame"><iframe data-src="../sky-lobby-3/[^>]*></iframe></div>\s*'
                     r'<div class="live-notes">', section) and "<svg" not in section
    # "Playing here: slide 5's morning, with 3 elevators": the same command, with the sky lobby added.
    pages = (ROOT / ".github" / "workflows" / "pages.yml").read_text()
    assert "python -m elevator compare --pattern morning --out-dir build-site/room" in pages
    assert "python -m elevator compare --pattern morning --sky-lobby 30 --out-dir build-site/sky-lobby-3" in pages
    assert "mkdir -p _site/sky-lobby-3 && cp build-site/sky-lobby-3/sky-lobby.html _site/sky-lobby-3/index.html" in pages
    assert 'test "$(wc -c < _site/sky-lobby-3/index.html)" -gt 100000' in pages
    assert "Playing here: slide 5's morning, with 3 elevators, without and with the sky lobby." in slide("A bonus, tried in one layout: the sky lobby")
    assert "the standard set-up" in readme_part("### 4.4 Express elevators and a sky lobby")
    assert "a 60-floor building, 3 elevators of capacity 10" in readme_part("## 4. Results")  # the standard set-up
