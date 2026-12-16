"""The charts, written through the command line (test point 6, display rule F9 in docs/display-rules.md).

Every point is checked against the `experiment` command's own table for the same runs: its value,
its colour (the legend's colour for the line it names), and its place on the axes. The main-result chart (#196): each
bar's wait and travel against `compare --seeds`, stacked from zero on one scale, the wait solid and the travel pale in the
scheduler's colour, with its total written above the bar and its wait inside it. README 4.5's two graphs (#165): the
breaking point graph is the morning P95 row, with no ring on its breaking points; the elevators graph starts from 0 and
marks the standard 3 elevators as the default. No chart draws a line across its plot but its axis, and Cara's picture
none across its floors (#201).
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
CHART_NAMES = (["main-result.svg", "weight-tradeoff.svg", "breaking-point.svg", "elevators-needed.svg"]
               + [f"wait-by-load-{p}.svg" for p in PATTERNS])
SCHEDULERS = {"Lowest Added Time": "lowest-added-time", "Nearest Car": "nearest-car", "Round Robin": "round-robin"}
WEIGHT_POINT = re.compile(r"(\w+), weight ([\d.]+): (average total|mean per-run P95 wait|mean per-run worst wait) ([\d.]+)")
WEIGHT_PANELS = (("Average total time", "average total", 0), ("95th percentile wait", "mean per-run P95 wait", 1),
                 ("Worst wait", "mean per-run worst wait", 2))  # fairness is both waits (#147)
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
def compare_table():
    # {(pattern, scheduler): (avg wait, avg in elevator, avg total)} from `compare --seeds 1`
    table, pattern = {}, None
    for line in command("compare", "--seeds", "1").splitlines():
        if line.startswith("Traffic: "):
            pattern = line.split()[1].rstrip(",")
        elif pattern and line.split() and line.split()[0] in SCHEDULERS.values():
            name, wait, ride, total, *_ = line.split()
            table[pattern, name] = (wait, ride, total)
    return table


@pytest.fixture(scope="module")
def weights_table():
    # {pattern: {weight: (average total, p95 wait, worst wait)}} from `experiment weights`
    table, pattern = {}, None
    for line in command("experiment", "weights", "--seeds", "1").splitlines():
        if line.startswith("Traffic: "):
            pattern = line.split()[1].rstrip(",")
            table[pattern] = {}
        elif pattern and re.match(r"[\d.]+ ", line):
            weight, average, p95, _, worst = line.split()
            table[pattern][weight] = (average, p95, worst)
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


@pytest.fixture(scope="module")
def elevators_table():
    # {(scheduler, elevators): average total} for morning traffic, from `experiment elevators`
    lines = command("experiment", "elevators", "--seeds", "1", "--pattern", "morning").splitlines()
    block = lines[lines.index("Average total time:") + 2:]
    table = {}
    for line in block[:6]:  # one row per building, 1 to 6 elevators
        elevators, *totals = line.split()
        table.update({(scheduler, elevators): total for scheduler, total in zip(SCHEDULERS.values(), totals)})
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


def test_charts_command_writes_seven_titled_svgs(charts):
    printed, svgs = charts
    assert sorted(svgs) == sorted(CHART_NAMES)
    assert all(name in printed for name in CHART_NAMES)

    weight = svgs["weight-tradeoff.svg"]
    assert weight.find(f"{SVG}title").text == "Average total time, 95th percentile wait and worst wait by fairness weight"
    texts = [t.text for t in weight.iter(f"{SVG}text")]
    assert texts.count("Fairness weight") == 3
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


def test_breaking_point_chart_is_the_morning_p95_row_with_3_and_5_elevators_on_one_scale_and_no_rings(charts, load_table):
    # Fred, #165: "Too many people lead to the design to break if we dont have enough elevators. And that breakin g point
    # is obvuious on graphs"; graph A, no rings: the lines bending up show the break
    chart = charts[1]["breaking-point.svg"]
    assert chart.find(f"{SVG}title").text == "95th percentile wait as passengers grow, with 3 and 5 elevators — morning traffic"
    texts = [t.text for t in chart.iter(f"{SVG}text")]
    assert "Too many passengers for 3 elevators: the long waits run away" in texts
    assert texts.count("Passengers") == 2
    colours = legend(chart)
    assert list(colours) == list(SCHEDULERS)
    plots = panels(chart)
    assert [heading(panel) for panel in plots] == ["3 elevators", "5 elevators"]
    seen, scales = [], []
    for panel, panel_elevators in zip(plots, ("3", "5")):
        found = []
        for x, y, fill, label in points(panel):
            scheduler, elevators, load, named, value = LOAD_POINT.fullmatch(label).groups()
            assert (named, elevators) == ("P95", panel_elevators)
            assert value == load_table["morning", SCHEDULERS[scheduler], elevators, load]["P95"]
            assert fill == colours[scheduler]
            seen.append((scheduler, elevators, load))
            found.append((x, y, float(load), float(value)))
        load_at = assert_linear([f[2] for f in found], [f[0] for f in found], rising=True)
        wait_at = assert_linear([f[3] for f in found], [f[1] for f in found], rising=False)
        bottom, left, right = axes(panel)
        assert (load_at(left), load_at(right)) == (pytest.approx(100, abs=1), pytest.approx(600, abs=1))
        assert wait_at(bottom) == pytest.approx(0, abs=1)
        top = min(float(line.get("y1")) for line in panel.iter(f"{SVG}line") if line.get("class") == "axis")
        assert all(top <= y <= bottom for _, y, *_ in found)  # the tallest line stays inside its panel
        scales.append(wait_at(bottom - 100))
    assert scales[0] == pytest.approx(scales[1], abs=0.5)
    assert sorted(seen) == sorted((s, e, load) for s in SCHEDULERS for e in ("3", "5")
                                  for load in ("100", "200", "300", "400", "500", "600"))
    assert all(c.get("aria-label") for c in chart.iter(f"{SVG}circle"))  # every circle is a point: no rings


def test_elevators_needed_chart_is_the_morning_average_total_with_1_to_6_elevators(charts, elevators_table):
    # Fred, #165: graph B, the other side of the breaking point: too few elevators for the same 300 passengers
    chart = charts[1]["elevators-needed.svg"]
    assert chart.find(f"{SVG}title").text == "Average total time with 1 to 6 elevators — morning traffic"
    texts = [t.text for t in chart.iter(f"{SVG}text")]
    assert "Too few elevators for 300 passengers: the average total time runs away" in texts
    colours = legend(chart)
    assert list(colours) == list(SCHEDULERS)
    (panel,) = panels(chart)
    found, seen = [], []
    for x, y, fill, label in points(panel):
        scheduler, elevators, value = re.fullmatch(r"([\w ]+), (\d) elevators?: average total ([\d.]+)", label).groups()
        assert value == elevators_table[SCHEDULERS[scheduler], elevators]
        assert fill == colours[scheduler]
        seen.append((scheduler, elevators))
        found.append((x, y, float(elevators), float(value)))
    assert sorted(seen) == sorted((s, str(e)) for s in SCHEDULERS for e in range(1, 7))
    count_at = assert_linear([f[2] for f in found], [f[0] for f in found], rising=True)
    total_at = assert_linear([f[3] for f in found], [f[1] for f in found], rising=False)
    bottom, left, right = axes(panel)
    assert (count_at(left), count_at(right)) == (pytest.approx(1, abs=0.01), pytest.approx(6, abs=0.01))
    assert total_at(bottom) == pytest.approx(0, abs=1)
    assert "Elevators" in [t.text for t in panel.iter(f"{SVG}text")]
    ticks = [t.text for t in panel.iter(f"{SVG}text") if float(t.get("y")) == bottom + 18]
    assert ticks == ["1", "2", "3 (default)", "4", "5", "6"]  # the standard building's 3, as the weight chart's "1 (default)"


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


ANIMATION_LOOK = {"background": "#10141c", "lines": ["#4fd1c5", "#f6c35b", "#9aa6b8"]}  # Fred, #122: the page's teal, gold, grey


def test_no_chart_draws_a_horizontal_line_across_its_plot_but_its_axis(charts):
    # Fred, #201: "remove the horizontal line everywhere": the values stay on the left, with no grid line across (F9);
    # in Cara's picture, the floors keep their numbers with no line across (F14).
    # The only long horizontal lines are the x axes; the legend's short swatches are 28 wide.
    cara = ET.parse(ROOT / "docs" / "figures" / "cara-tries.svg").getroot()  # its floors keep their numbers (F14)
    # and Cara waits as "▲1", as the pages show people waiting (E2), in each of its three parts, with no dot (#201)
    assert [t.text for t in cara.iter(f"{SVG}text")].count("▲1") == 3 and not cara.findall(f".//{SVG}circle[@fill='#ffe082']")
    for name, svg in [*charts[1].items(), ("cara-tries.svg", cara)]:
        for line in svg.iter(f"{SVG}line"):
            flat = line.get("y1") == line.get("y2") and float(line.get("x2")) - float(line.get("x1")) > 100
            assert not flat or line.get("class") == "axis", name


def test_every_chart_has_the_animation_pages_look_written_and_published(charts):
    page = (ROOT / "elevator_tools" / "animation_page.html").read_text(encoding="utf-8")
    font = re.search(r"body \{[^}]*font: [^ ]+ ([^;]+);", page).group(1)
    assert all(colour in page for colour in [ANIMATION_LOOK["background"], *ANIMATION_LOOK["lines"]])
    published = {path.name: ET.parse(path).getroot() for path in (ROOT / "docs" / "figures").glob("*.svg")}
    # the charts; Cara (F14), section 5's four steps (F15), the code (F16), the t-test page's bell curves (F17)
    fixed = ["cara-tries.svg", "how-results-are-checked.svg", "code-layout.svg", "bell-curve.svg", "bell-curve-p.svg"]
    assert sorted(published) == sorted([*charts[1], *fixed])
    for svg in [*charts[1].values(), *published.values()]:
        assert svg.find(f"{SVG}rect").get("fill") == ANIMATION_LOOK["background"]
        assert font in [svg.get("font-family"), *(g.get("font-family") for g in svg.iter(f"{SVG}g"))]
    for name in CHART_NAMES:
        for svg in (charts[1][name], published[name]):
            assert list(legend(svg).values()) == ANIMATION_LOOK["lines"]


MAIN_BAR = re.compile(r"(Morning|Evening|Lunchtime), ([\w ]+): average (wait|travel) ([\d.]+) \(average total ([\d.]+)\)")


def test_main_result_chart_stacks_each_schedulers_wait_and_travel_from_zero_as_compare_prints_them(charts, compare_table):
    # #196 (Fred, 16 Dec): a chart of the main result at the top of Results, a bar per scheduler in each traffic
    # pattern, waiting and riding stacked: the whole gain is in the wait.
    svg = charts[1]["main-result.svg"]
    assert svg.find(f"{SVG}title").text == "Average wait and travel time per passenger, by scheduler and traffic pattern"
    axis = next(float(line.get("y1")) for line in svg.iter(f"{SVG}line") if line.get("class") == "axis" and line.get("y1") == line.get("y2"))
    bars = {}
    for rect in svg.iter(f"{SVG}rect"):
        if rect.get("aria-label"):
            pattern, name, part, value, total = MAIN_BAR.fullmatch(rect.get("aria-label")).groups()
            bars[pattern.lower(), SCHEDULERS[name], part] = (value, total, rect)
    assert len(bars) == 18 and len(compare_table) == 9
    bottom = lambda rect: float(rect.get("y")) + float(rect.get("height"))
    for (pattern, name), (wait, ride, total) in compare_table.items():
        (w, w_total, wait_bar), (r, r_total, ride_bar) = bars[pattern, name, "wait"], bars[pattern, name, "travel"]
        assert (w, r, w_total, r_total) == (wait, ride, total, total), (pattern, name)
        # each coordinate is written to 2 decimals
        assert bottom(wait_bar) == pytest.approx(axis, abs=0.02) and bottom(ride_bar) == pytest.approx(float(wait_bar.get("y")), abs=0.02)
        assert wait_bar.get("fill") == ride_bar.get("fill") == legend(svg)[next(k for k, v in SCHEDULERS.items() if v == name)]
        assert float(ride_bar.get("fill-opacity")) < 1 and wait_bar.get("fill-opacity") is None  # riding pale, waiting solid
        # its total above the bar and its wait inside the solid part, centred on the bar (F9)
        centre = float(wait_bar.get("x")) + float(wait_bar.get("width")) / 2
        written = [(float(t.get("y")), float(t.text)) for t in svg.iter(f"{SVG}text")
                   if re.fullmatch(r"[\d.]+", t.text or "") and abs(float(t.get("x")) - centre) < 0.5]
        assert any(y < float(ride_bar.get("y")) and abs(v - float(total)) < 0.06 for y, v in written), (pattern, name, "total")
        assert any(float(wait_bar.get("y")) < y < bottom(wait_bar) and abs(v - float(wait)) < 0.06 for y, v in written), (pattern, name, "wait")
    scale = [float(rect.get("height")) / float(value) for value, _, rect in bars.values()]
    assert max(scale) == pytest.approx(min(scale), rel=0.01), "every bar on one scale, from zero"
