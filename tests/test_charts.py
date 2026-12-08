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


def legend_styles(root):
    # {line name: (colour, dash pattern or None)}, from every legend row's sample lines and the names beside them
    groups = [g for g in root.iter(f"{SVG}g") if g.get("class") == "legend"]
    lines = [line for group in groups for line in group.iter(f"{SVG}line")]
    names = [text.text for group in groups for text in group.iter(f"{SVG}text")]
    return {name: (line.get("stroke"), line.get("stroke-dasharray")) for name, line in zip(names, lines)}


def legend(root):
    # {line name: colour}
    return {name: colour for name, (colour, _) in legend_styles(root).items()}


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


def test_charts_command_writes_four_titled_svgs(charts):
    printed, svgs = charts
    names = ["weight-tradeoff.svg"] + [f"wait-by-load-{pattern}.svg" for pattern in PATTERNS]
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
        assert chart.find(f"{SVG}desc").text == ("Three schedulers with 3 elevators (solid lines) and 5 elevators (dashed lines), "
                                                 "1 seeds per load; lines show the mean of each run's percentile.")
        texts = [t.text for t in chart.iter(f"{SVG}text")]
        assert texts.count("Passenger count") == 3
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


def test_every_load_point_is_the_experiment_figure_for_3_or_5_elevators_in_its_scheduler_colour(charts, load_table):
    for pattern in PATTERNS:
        chart = charts[1][f"wait-by-load-{pattern}.svg"]
        colours = legend(chart)
        assert list(colours) == [*SCHEDULERS, "3 elevators", "5 elevators"]
        seen = []
        for panel, percentile in zip(panels(chart), ("P50", "P95", "P99")):
            for _, _, fill, label in points(panel):
                scheduler, elevators, load, named, value = LOAD_POINT.fullmatch(label).groups()
                assert named == percentile
                assert value == load_table[pattern, SCHEDULERS[scheduler], elevators, load][percentile]
                assert fill == colours[scheduler]
                seen.append((percentile, scheduler, elevators, load))
        assert sorted(seen) == sorted((p, s, e, load) for p in ("P50", "P95", "P99") for s in SCHEDULERS for e in ("3", "5")
                                      for load in ("100", "200", "300", "400", "500", "600"))


def test_each_load_line_joins_one_schedulers_points_solid_for_3_elevators_and_dashed_for_5(charts):
    for pattern in PATTERNS:
        chart = charts[1][f"wait-by-load-{pattern}.svg"]
        styles = legend_styles(chart)
        assert [dash for name, (_, dash) in styles.items() if name in SCHEDULERS] == [None] * 3
        assert styles["3 elevators"][1] is None and styles["5 elevators"][1]
        for panel in panels(chart):
            lines = {}
            for x, y, _, label in points(panel):
                scheduler, elevators, *_ = LOAD_POINT.fullmatch(label).groups()
                lines.setdefault((scheduler, elevators), []).append(f"{x:.2f},{y:.2f}")
            drawn = {line.get("points"): line for line in panel.iter(f"{SVG}polyline")}
            assert len(lines) == len(drawn) == 6
            for (scheduler, elevators), coords in lines.items():
                line = drawn[" ".join(coords)]
                assert line.get("stroke") == styles[scheduler][0]
                assert line.get("stroke-dasharray") == styles[f"{elevators} elevators"][1]


def test_points_sit_on_straight_scales_and_load_panels_span_the_loads_from_zero_wait(charts):
    _, svgs = charts
    for plot in panels(svgs["weight-tradeoff.svg"]):
        found = [(y, float(WEIGHT_POINT.fullmatch(label).group(4))) for _, y, _, label in points(plot)]
        value_at = assert_linear([value for _, value in found], [y for y, _ in found], rising=False)
        lowest = min(value for _, value in found)
        assert lowest * 0.9 < value_at(axes(plot)[0]) < lowest  # the scale starts just below the lowest figure

    for pattern in PATTERNS:
        for panel in panels(svgs[f"wait-by-load-{pattern}.svg"]):
            found = [(x, y, *map(float, LOAD_POINT.fullmatch(label).groups()[2::2])) for x, y, _, label in points(panel)]
            loads, waits = [load for *_, load, _ in found], [wait for *_, wait in found]
            load_at = assert_linear(loads, [x for x, *_ in found], rising=True)
            wait_at = assert_linear(waits, [y for _, y, *_ in found], rising=False)
            bottom, left, right = axes(panel)
            assert (load_at(left), load_at(right)) == (pytest.approx(100, abs=1), pytest.approx(600, abs=1))
            assert wait_at(bottom) == pytest.approx(0, abs=1)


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
