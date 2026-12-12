"""The charts, written through the command line (test point 6, display rule F9 in docs/display-rules.md).

Every point is checked against the `experiment` command's own table for the same runs: its value,
its colour (the legend's colour for the line it names), and its place on the axes.
"""

import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SVG = "{http://www.w3.org/2000/svg}"
PATTERNS = ("morning", "evening", "lunchtime")
SCHEDULERS = {"Lowest added time": "lowest-added-time", "Nearest car": "nearest-car", "Round robin": "round-robin"}
WEIGHT_POINT = re.compile(r"(\w+), weight ([\d.]+): (average total|mean per-run P95 wait) ([\d.]+)")
WEIGHT_PANELS = (("Average total time", "average total", 0), ("95th percentile wait", "mean per-run P95 wait", 1))
LOAD_POINT = re.compile(r"([\w ]+), (\d) elevators, (\d+) passengers: mean per-run (P\d\d) wait ([\d.]+)")


def command(*args):
    return subprocess.run([sys.executable, "-m", "elevator", *args], cwd=ROOT, capture_output=True, text=True,
                          check=True).stdout


@pytest.fixture(scope="module")
def charts(tmp_path_factory):
    out = tmp_path_factory.mktemp("figures")
    printed = command("charts", "--seeds", "1", "--out-dir", str(out))
    return printed, {path.name: ET.parse(path).getroot() for path in out.glob("*.svg")}


@pytest.fixture(scope="module")
def weights_table():
    # {pattern: {weight: (average total, p95 wait)}} from `experiment weights`
    table, pattern = {}, None
    for line in command("experiment", "weights", "--seeds", "1").splitlines():
        if line.startswith("Traffic: "):
            pattern = line.split()[1].rstrip(",")
            table[pattern] = {}
        elif pattern and re.match(r"[\d.]+ ", line):
            weight, average, p95, *_ = line.split()
            table[pattern][weight] = (average, p95)
    return table


@pytest.fixture(scope="module")
def load_table():
    # {(pattern, scheduler, elevators, load): {"P50": ..., "P95": ..., "P99": ...}} from `experiment load`
    table, pattern, scheduler = {}, None, None
    for elevators in ("3", "5"):
        for line in command("experiment", "load", "--seeds", "1", "--elevators", elevators).splitlines():
            if line.startswith("Traffic: "):
                pattern = line.split()[1].rstrip(",")
            elif line.endswith(":") and " " not in line:
                scheduler = line[:-1]
            elif re.match(r"\d+ ", line):
                load, p50, p95, p99, *_ = line.split()
                table[pattern, scheduler, elevators, load] = {"P50": p50, "P95": p95, "P99": p99}
    return table


def points(group):
    return [(float(c.get("cx")), float(c.get("cy")), c.get("fill"), c.get("aria-label")) for c in group.iter(f"{SVG}circle")]


def legend(root):
    # {line name: colour}, from the legend's sample lines and the names beside them
    group = next(g for g in root.iter(f"{SVG}g") if g.get("class") == "legend")
    return {text.text: line.get("stroke") for text, line in zip(group.iter(f"{SVG}text"), group.iter(f"{SVG}line"))}


def heading(panel):
    return next(t.text for t in panel.iter(f"{SVG}text") if t.get("font-weight") == "bold")


def panels(root):
    return [g for g in root.iter(f"{SVG}g") if g.get("class") == "panel"]


def axes(panel):
    # the x axis's y, its left and right ends, from the two lines marked as axes
    x_axis = next(line for line in panel.iter(f"{SVG}line") if line.get("class") == "axis" and line.get("y1") == line.get("y2"))
    return float(x_axis.get("y1")), float(x_axis.get("x1")), float(x_axis.get("x2"))


def assert_linear(values, positions, rising):
    # positions follow values on one straight scale; rising: a bigger value sits further right (x) or higher up (smaller y)
    (v0, p0), (v1, p1) = min(zip(values, positions)), max(zip(values, positions))
    scale = (p1 - p0) / (v1 - v0)
    assert (scale > 0) == rising
    for value, position in zip(values, positions):
        assert position == pytest.approx(p0 + (value - v0) * scale, abs=0.6)
    return lambda position: v0 + (position - p0) / scale


def test_charts_command_writes_five_titled_svgs(charts):
    printed, svgs = charts
    names = ["weight-tradeoff.svg", "passed-over.svg"] + [f"wait-by-load-{pattern}.svg" for pattern in PATTERNS]
    assert sorted(svgs) == sorted(names)
    assert all(name in printed for name in names)

    weight = svgs["weight-tradeoff.svg"]
    assert weight.find(f"{SVG}title").text == "Average total time and 95th percentile wait by fairness weight"
    texts = [t.text for t in weight.iter(f"{SVG}text")]
    assert texts.count("Fairness weight") == 2
    assert "Time steps (lower is better)" in texts
    for pattern in PATTERNS:
        chart = svgs[f"wait-by-load-{pattern}.svg"]
        assert chart.find(f"{SVG}title").text == f"Wait percentiles as traffic load grows — {pattern} traffic"
        assert chart.find(f"{SVG}desc").text == ("Three schedulers with 3 elevators (left) and 5 elevators (right), "
                                                 "1 seeds per load; lines show the mean of each run's percentile.")
        texts = [t.text for t in chart.iter(f"{SVG}text")]
        assert texts.count("Passenger count") == 6
        assert "Mean per-run percentile wait (time steps)" in texts
        assert "3 and 5 elevators · 60 floors · capacity 10 · mean per-run percentiles across 1 seeded runs" in texts


def test_every_weight_point_is_the_experiment_figure_in_its_pattern_colour(charts, weights_table):
    weight = charts[1]["weight-tradeoff.svg"]
    colours = legend(weight)
    assert list(colours) == ["Morning", "Evening", "Lunchtime"]
    plots = panels(weight)
    assert [heading(panel) for panel in plots] == [title for title, *_ in WEIGHT_PANELS]
    for panel, (_, figure, column) in zip(plots, WEIGHT_PANELS):
        seen = []
        for _, _, fill, label in points(panel):
            pattern, w, named, value = WEIGHT_POINT.fullmatch(label).groups()
            assert named == figure
            assert value == weights_table[pattern.lower()][w][column]
            assert fill == colours[pattern]
            seen.append((pattern, w))
        assert sorted(seen) == sorted((p.capitalize(), w) for p in PATTERNS for w in weights_table[p])


def test_every_load_point_is_the_experiment_figure_in_its_panel_for_3_or_5_elevators_in_its_scheduler_colour(
        charts, load_table):
    for pattern in PATTERNS:
        chart = charts[1][f"wait-by-load-{pattern}.svg"]
        colours = legend(chart)
        assert list(colours) == list(SCHEDULERS)
        plots = panels(chart)
        assert [heading(panel) for panel in plots] == [f"{p} wait, {e} elevators" for p in ("P50", "P95", "P99") for e in (3, 5)]
        seen = []
        for panel in plots:
            percentile, panel_elevators = re.fullmatch(r"(P\d\d) wait, (\d) elevators", heading(panel)).groups()
            for _, _, fill, label in points(panel):
                scheduler, elevators, load, named, value = LOAD_POINT.fullmatch(label).groups()
                assert (named, elevators) == (percentile, panel_elevators)
                assert value == load_table[pattern, SCHEDULERS[scheduler], elevators, load][percentile]
                assert fill == colours[scheduler]
                seen.append((percentile, scheduler, elevators, load))
        assert sorted(seen) == sorted((p, s, e, load) for p in ("P50", "P95", "P99") for s in SCHEDULERS for e in ("3", "5")
                                      for load in ("100", "200", "300", "400", "500", "600"))


def test_each_load_line_joins_one_schedulers_points_in_its_colour(charts):
    for pattern in PATTERNS:
        chart = charts[1][f"wait-by-load-{pattern}.svg"]
        colours = legend(chart)
        for panel in panels(chart):
            lines = {}
            for x, y, _, label in points(panel):
                scheduler = LOAD_POINT.fullmatch(label).group(1)
                lines.setdefault(scheduler, []).append(f"{x:.2f},{y:.2f}")
            drawn = {line.get("points"): line for line in panel.iter(f"{SVG}polyline")}
            assert len(lines) == len(drawn) == 3
            for scheduler, coords in lines.items():
                assert drawn[" ".join(coords)].get("stroke") == colours[scheduler]


def test_points_sit_on_straight_scales_and_load_panels_span_the_loads_from_zero_wait(charts):
    _, svgs = charts
    for plot in panels(svgs["weight-tradeoff.svg"]):
        found = [(y, float(WEIGHT_POINT.fullmatch(label).group(4))) for _, y, _, label in points(plot)]
        value_at = assert_linear([value for _, value in found], [y for y, _ in found], rising=False)
        lowest = min(value for _, value in found)
        assert lowest * 0.9 < value_at(axes(plot)[0]) < lowest  # the scale starts just below the lowest figure

    for pattern in PATTERNS:
        plots = panels(svgs[f"wait-by-load-{pattern}.svg"])
        for fewer, more in zip(plots[::2], plots[1::2]):  # one row: 3 elevators, then 5
            scales = []
            for panel in (fewer, more):
                found = [(x, y, *map(float, LOAD_POINT.fullmatch(label).groups()[2::2])) for x, y, _, label in points(panel)]
                loads, waits = [load for *_, load, _ in found], [wait for *_, wait in found]
                load_at = assert_linear(loads, [x for x, *_ in found], rising=True)
                wait_at = assert_linear(waits, [y for _, y, *_ in found], rising=False)
                bottom, left, right = axes(panel)
                assert (load_at(left), load_at(right)) == (pytest.approx(100, abs=1), pytest.approx(600, abs=1))
                assert wait_at(bottom) == pytest.approx(0, abs=1)
                scales.append(wait_at(bottom - 100))
            assert scales[0] == pytest.approx(scales[1], abs=0.5)  # the row's two panels share one scale
            assert axes(fewer)[2] < axes(more)[1]  # 5 elevators to the right of 3


def test_every_weight_is_written_along_the_bottom_evenly_spaced_under_its_points(charts):
    weight = charts[1]["weight-tradeoff.svg"]
    for panel in panels(weight):
        bottom, left, right = axes(panel)
        ticks = {t.text: float(t.get("x")) for t in panel.iter(f"{SVG}text") if float(t.get("y")) == bottom + 18}
        assert list(ticks) == ["0", "0.25", "0.5", "1 (default)", "2", "4", "8"]
        xs = list(ticks.values())
        assert xs[0] == pytest.approx(left) and xs[-1] == pytest.approx(right)
        assert all(b - a == pytest.approx((right - left) / 6, abs=0.02) for a, b in zip(xs, xs[1:]))
        for x, _, _, label in points(panel):
            w = WEIGHT_POINT.fullmatch(label).group(2)
            assert x == pytest.approx(ticks["1 (default)" if w == "1" else w], abs=0.01)


def test_the_passed_over_drawing_shows_the_readme_example_at_the_steps_the_runs_give(charts):
    # #117, the owner's approved frames; #120, drawn as the animation page draws a step: an elevator is a ring that fills
    # as it fills and turns red when full, people waiting are a dot by their elevator's door, Pia has a white ring, and a
    # left-behind is a red ring by the door of the elevator that was full. Traced by hand from the runs of
    # examples/pia-passed-over.csv: round robin, at 1 both elevators reach floor 2 where a group of 8 waits, 4 for each,
    # and Pia has called from 3; at 4 both are at floor 4 full, Pia was left behind by E1 and called again, given E2;
    # at 22 E2 (full) left her behind, given E1, coming down empty from floor 10 with 4 of the next group waiting for it;
    # lowest added time, at 237 E1 reaches floor 3 with 3 people (3 newcomers sent to it at 234, not 4), 5 wait for E2.
    _, svgs = charts
    frames = [g for g in svgs["passed-over.svg"].iter(f"{SVG}g") if g.get("class") == "frame"]
    texts = [[t.text for t in frame.iter(f"{SVG}text") if t.get("class") == "words"] for frame in frames]
    assert [t[:2] for t in texts] == [["Round robin", "time 1"], ["Round robin", "time 4"],
                                      ["Round robin", "time 22, and every trip after"], ["Lowest added time", "time 237"]]
    assert [" ".join(t[-2:]) for t in texts] == [
        "8 people call from floor 2, Pia from floor 3 a step later, all to floor 10",
        "both elevators fill up at floor 2 and pass Pia full",
        "a new group fills them again: Pia waits as long as groups come",
        "Pia has waited long: one newcomer fewer for her elevator, a seat for her",
    ]

    def titled(frame, kind):
        return [g.find(f"{SVG}title").text for g in frame.iter(f"{SVG}g") if g.get("class") == kind]

    assert [titled(frame, "elevator") for frame in frames] == [
        ["E1 at floor 2, empty", "E2 at floor 2, empty"],
        ["E1 at floor 4, 4 people (full), going up", "E2 at floor 4, 4 people (full), going up"],
        ["E1 at floor 6, empty, going down", "E2 at floor 4, 4 people (full), going up"],
        ["E1 at floor 3, 3 people", "E2 at floor 7, empty, going down"],
    ]
    assert [titled(frame, "waiting") for frame in frames] == [
        ["4 waiting at floor 2 for E1", "Pia waiting at floor 3 for E1", "4 waiting at floor 2 for E2"],
        ["Pia waiting at floor 3 for E2"],
        ["4 waiting at floor 2 for E1", "Pia waiting at floor 3 for E1"],
        ["Pia waiting at floor 3 for E1", "5 waiting at floor 2 for E2"],
    ]
    assert [titled(frame, "left-behind") for frame in frames] == [
        [], ["Left behind at floor 3: E1 was full"], ["Left behind at floor 3: E2 was full"], []]
    rings = [[c.get("stroke") for c in frame.iter(f"{SVG}circle") if c.get("class") == "load"] for frame in frames]
    assert rings == [["#4fd1c5", "#4fd1c5"], ["#ff5c5c", "#ff5c5c"], ["#4fd1c5", "#ff5c5c"], ["#4fd1c5", "#4fd1c5"]]
    # How full each ring is drawn: its coloured arc over the whole ring, as on the page (load / capacity 4).
    filled = [[round(float(c.get("stroke-dasharray").split()[0]) / float(c.get("stroke-dasharray").split()[1]), 2)
               for c in frame.iter(f"{SVG}circle") if c.get("class") == "load"] for frame in frames]
    assert filled == [[0, 0], [1, 1], [0, 1], [0.75, 0]]
    # The arrow is on the side the elevator moves next: above it going up, below going down; none when it stops next.
    sides = []
    for frame in frames:
        ring_y = {c.get("cx"): float(c.get("cy")) for c in frame.iter(f"{SVG}circle") if c.get("class") == "load"}
        tips = [(p.get("d").split()[0][1:], float(p.get("d").split()[1])) for p in frame.iter(f"{SVG}path")
                if p.get("class") == "arrow"]  # each arrow's tip: "M<x of its elevator> <y>"
        sides.append(["above" if y < ring_y[x] else "below" for x, y in tips])
    assert sides == [[], ["above", "above"], ["below", "above"], ["below"]]
    # Pia, and only Pia, has the white ring and her name; a dot's size and colour follow the page's, with a smaller unit
    # (F13: 0.36 of a floor's 30 units): one person 30 x 0.36 x (0.5 + 0.65) = 12.42, pale yellow; 4 people 19.44 and
    # 5 people 21.10, redder (the page's mix from rgb(255,224,130) towards rgb(214,48,49) by log2(n) / log2(20)).
    for frame in frames:
        for g in frame.iter(f"{SVG}g"):
            if g.get("class") == "waiting":
                pia = g.find(f"{SVG}title").text.startswith("Pia")
                ring = g.find(f"{SVG}circle[@class='followed']")
                assert (ring is not None and ring.get("stroke") == "#fff") == pia
                assert ("Pia" in [t.text for t in g.iter(f"{SVG}text")]) == pia
    dots = {(round(float(c.get("r")), 2), c.get("fill")) for frame in frames for c in frame.iter(f"{SVG}circle")
            if c.get("class") == "crowd"}
    assert dots == {(12.42, "rgb(255,224,130)"), (19.44, "rgb(236,143,93)"), (21.1, "rgb(233,129,86)")}


def test_the_published_passed_over_drawing_is_the_one_the_runs_give_today():
    from elevator_display.charts import passed_over_drawing

    assert (ROOT / "docs" / "figures" / "passed-over.svg").read_text(encoding="utf-8") == passed_over_drawing()


def test_the_drawings_example_is_the_example_file():
    import csv

    from elevator_display.charts import passed_over_requests

    with open(ROOT / "examples" / "pia-passed-over.csv", newline="") as file:
        rows = [(int(r["time"]), r["id"], int(r["source"]), int(r["dest"])) for r in csv.DictReader(file)]
    assert rows == passed_over_requests()


ANIMATION_LOOK = {"background": "#10141c", "lines": ["#4fd1c5", "#f6c35b", "#9aa6b8"]}  # Fred, #122: the page's teal, gold, grey


def test_every_chart_has_the_animation_pages_look_written_and_published(charts):
    page = (ROOT / "elevator_display" / "animation_page.html").read_text(encoding="utf-8")
    font = re.search(r"body \{[^}]*font: [^ ]+ ([^;]+);", page).group(1)
    assert all(colour in page for colour in [ANIMATION_LOOK["background"], *ANIMATION_LOOK["lines"]])
    published = {path.name: ET.parse(path).getroot() for path in (ROOT / "docs" / "figures").glob("*.svg")}
    assert sorted(published) == sorted(charts[1])
    for svg in [*charts[1].values(), *published.values()]:
        assert svg.find(f"{SVG}rect").get("fill") == ANIMATION_LOOK["background"]
        assert font in [svg.get("font-family"), *(g.get("font-family") for g in svg.iter(f"{SVG}g"))]
    for name in ["weight-tradeoff.svg"] + [f"wait-by-load-{pattern}.svg" for pattern in PATTERNS]:
        for svg in (charts[1][name], published[name]):
            assert list(legend(svg).values()) == ANIMATION_LOOK["lines"]
