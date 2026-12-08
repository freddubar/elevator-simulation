"""The experiments command (`python -m elevator experiment ...`): tables and charts over many runs.

Tested through the command line: each figure must match running `simulate` on each seed's requests.
"""

import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from elevator.schedulers import LowestAddedTime
from elevator.simulation import Config, simulate
from elevator.traffic import generate

ROOT = Path(__file__).resolve().parent.parent
SVG = "{http://www.w3.org/2000/svg}"
WEIGHTS = ["0", "0.25", "0.5", "1", "2", "4", "8"]


def experiment(*args):
    return subprocess.run(
        [sys.executable, "-m", "elevator", "experiment", *args], cwd=ROOT, capture_output=True, text=True
    )


def table(out, title_start):
    """The rows (split on spaces) of the table under the line starting with `title_start`."""
    lines = out.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(title_start))
    rows = []
    for line in lines[start + 2:]:
        if not line.strip():
            break
        rows.append(line.split())
    return lines[start + 1].split("  "), rows


def chart_series(path):
    """Each line of the chart: its name and its points' (x, y, label)."""
    svg = ET.parse(path).getroot()  # fails unless the file is well-formed XML
    assert svg.tag == f"{SVG}svg"
    return {
        group.get("data-name"): [
            (float(point.get("data-x")), float(point.get("data-y")), point.get("data-label"))
            for point in group.iter(f"{SVG}circle")
        ]
        for group in svg.iter(f"{SVG}g")
        if group.get("class") == "series"
    }


def test_the_weights_experiment_runs_each_weight_on_each_seeds_requests_and_charts_them(tmp_path):
    done = experiment(
        "weights", "--pattern", "lunchtime", "--seeds", "3", "--passengers", "120", "--duration", "300",
        "--floors", "12", "--elevators", "2", "--out-dir", str(tmp_path),
    )
    assert done.returncode == 0, done.stderr

    title = "Traffic: lunchtime, 120 passengers over 300 time steps, seeds 1-3 (2 elevators, 12 floors, capacity 10)"
    header, rows = table(done.stdout, title)
    assert [cell.strip() for cell in header if cell.strip()] == ["weight", "avg total", "p95 wait", "p99 wait", "worst wait"]
    config = Config(elevators=2, floors=12)
    expected_points = []
    for weight, cells in zip(WEIGHTS, rows, strict=True):
        summaries = [
            simulate(generate("lunchtime", 120, 12, 300, seed), config, LowestAddedTime(weight=float(weight))).summary
            for seed in (1, 2, 3)
        ]

        def mean(figure):
            return sum(getattr(s, figure) for s in summaries) / 3

        assert cells == [
            weight, f"{mean('total_average'):.2f}", f"{mean('wait_p95'):.1f}", f"{mean('wait_p99'):.1f}",
            f"{mean('wait_max'):.1f}",
        ]
        expected_points.append((mean("total_average"), mean("wait_max"), weight))
    # The weight changes something on this traffic, so the rows are not all one run repeated; and with
    # over 100 passengers the 99th percentile is not simply the worst wait.
    assert len({tuple(cells[1:]) for cells in rows}) > 1
    assert all(cells[3] != cells[4] for cells in rows)

    chart = tmp_path / "weights.svg"
    assert f"Chart: {chart}" in done.stdout
    points = chart_series(chart)
    assert list(points) == ["lunchtime"]
    assert [label for _, _, label in points["lunchtime"]] == WEIGHTS
    for (x, y, _), (average_total, worst_wait, _) in zip(points["lunchtime"], expected_points):
        assert (x, y) == (pytest.approx(average_total, abs=1e-4), pytest.approx(worst_wait, abs=1e-4))


def test_the_weights_experiment_covers_every_traffic_pattern_by_default_one_line_each(tmp_path):
    done = experiment("weights", "--seeds", "1", "--passengers", "5", "--duration", "30", "--out-dir", str(tmp_path))
    assert done.returncode == 0, done.stderr

    assert [line.split(",")[0] for line in done.stdout.splitlines() if line.startswith("Traffic:")] == [
        "Traffic: morning", "Traffic: evening", "Traffic: lunchtime",
    ]
    assert "seed 1 (" in done.stdout  # one seed: "seed 1", not "seeds 1-1"
    points = chart_series(tmp_path / "weights.svg")
    assert list(points) == ["morning", "evening", "lunchtime"]
    assert all([label for _, _, label in line] == WEIGHTS for line in points.values())


def test_the_experiments_refuse_settings_they_cannot_run(tmp_path):
    refused = experiment("weights", "--seeds", "0", "--out-dir", str(tmp_path))
    assert refused.returncode == 2 and "--seeds must be at least 1" in refused.stderr
    refused = experiment("weights", "--passengers", "0", "--out-dir", str(tmp_path))
    assert refused.returncode == 2 and "passengers must be at least 1" in refused.stderr
    refused = experiment("speed", "--out-dir", str(tmp_path))
    assert refused.returncode == 2 and "invalid choice: 'speed'" in refused.stderr


def test_the_experiments_default_to_10_seeds_of_1800_steps_in_the_default_building_and_write_to_output_experiments(tmp_path):
    # Run from an empty folder with only the number of passengers and the pattern set, so the other
    # settings are the defaults (F1) and the chart lands in the default folder (F3).
    done = subprocess.run(
        [sys.executable, "-m", "elevator", "experiment", "weights", "--pattern", "morning", "--passengers", "2"],
        cwd=tmp_path, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(ROOT)},
    )
    assert done.returncode == 0, done.stderr

    assert "Traffic: morning, 2 passengers over 1800 time steps, seeds 1-10 (3 elevators, 60 floors, capacity 10)" in done.stdout
    assert "Chart: output/experiments/weights.svg" in done.stdout
    assert list(chart_series(tmp_path / "output" / "experiments" / "weights.svg")) == ["morning"]


def test_the_experiments_default_to_300_passengers():
    # Checked through the help text, which shows the value the command really uses: a run of 300
    # passengers at every weight would take seconds.
    done = subprocess.run([sys.executable, "-m", "elevator", "experiment", "--help"], cwd=ROOT, capture_output=True, text=True)
    help_text = " ".join(done.stdout.split())

    assert "--passengers PASSENGERS people per traffic (default: 300)" in help_text
SCHEDULER_NAMES = ["lowest-added-time", "nearest-car", "round-robin"]


def tables(out, title_start):
    """Every table under the line starting with `title_start`, by the line naming it (the line before its header)."""
    lines = out.splitlines()
    i = next(i for i, line in enumerate(lines) if line.startswith(title_start)) + 1
    found = {}
    while i < len(lines) and lines[i].strip():
        name, i = lines[i], i + 2  # the table's name, then its header
        rows = []
        while i < len(lines) and lines[i].strip() and not lines[i].endswith(":"):
            rows.append(lines[i].split())
            i += 1
        found[name] = rows
    return found


def panel_texts(path):
    """Each panel's title -> its y tick labels (as numbers) and its point labels (as written)."""
    svg = ET.parse(path).getroot()
    found = {}
    for panel in svg.iter(f"{SVG}g"):
        if panel.get("class") == "panel":
            texts = list(panel.iter(f"{SVG}text"))
            y_ticks = [float(t.text.replace(",", "")) for t in texts if t.get("text-anchor") == "end"]
            labels = [t.text for t in texts if t.get("class") == "point-label"]
            rings = [(c.get("cx"), c.get("cy")) for c in panel.iter(f"{SVG}circle") if "ring" in c.get("class", "").split()]
            found[panel.get("data-title")] = {"y_ticks": y_ticks, "labels": labels, "rings": rings}
    return found


def chart_points(path):
    """Each panel's title -> each line's name -> its points' attributes."""
    svg = ET.parse(path).getroot()
    return {
        panel.get("data-title"): {
            group.get("data-name"): [point.attrib for point in group.iter(f"{SVG}circle")]
            for group in panel.iter(f"{SVG}g") if group.get("class") == "series"
        }
        for panel in svg.iter(f"{SVG}g") if panel.get("class") == "panel"
    }


def test_the_elevators_experiment_runs_every_scheduler_with_1_to_6_elevators_on_each_seeds_requests(tmp_path):
    done = experiment(
        "elevators", "--pattern", "evening", "--seeds", "2", "--passengers", "40", "--duration", "150",
        "--floors", "15", "--out-dir", str(tmp_path),
    )
    assert done.returncode == 0, done.stderr

    found = tables(done.stdout, "Traffic: evening, 40 passengers over 150 time steps, seeds 1-2 (1-6 elevators, 15 floors, capacity 10)")
    assert list(found) == ["Average total time:", "95th percentile wait:"]
    expected = {}
    for count in range(1, 7):
        for name in SCHEDULER_NAMES:
            summaries = [simulate(generate("evening", 40, 15, 150, seed), Config(elevators=count, floors=15), name).summary
                         for seed in (1, 2)]
            expected[count, name] = (sum(s.total_average for s in summaries) / 2, sum(s.wait_p95 for s in summaries) / 2)
    assert found["Average total time:"] == [
        [str(count), *(f"{expected[count, name][0]:.2f}" for name in SCHEDULER_NAMES)] for count in range(1, 7)
    ]
    assert found["95th percentile wait:"] == [
        [str(count), *(f"{expected[count, name][1]:.1f}" for name in SCHEDULER_NAMES)] for count in range(1, 7)
    ]

    # The chart: average total time against the number of elevators, one line per scheduler. The y axis
    # covers the values from 2 elevators up; a higher value (1 elevator, overloaded) sits on the top edge.
    chart = tmp_path / "elevators.svg"
    assert f"Chart: {chart}" in done.stdout
    panels = chart_points(chart)
    assert list(panels) == ["evening"]
    assert list(panels["evening"]) == SCHEDULER_NAMES
    cap = max(expected[count, name][0] for count in range(2, 7) for name in SCHEDULER_NAMES)
    tops = set()
    for name, points in panels["evening"].items():
        assert [(float(p["data-x"]), float(p["data-y"])) for p in points] == [
            (count, pytest.approx(expected[count, name][0], abs=1e-3)) for count in range(1, 7)
        ]
        for p in points:
            if p.get("data-off-scale"):
                assert float(p["data-y"]) > cap
                tops.add(p["cy"])
            else:
                assert float(p["data-y"]) <= cap or p["data-x"] == "1"
    assert expected[1, "round-robin"][0] > cap  # here 1 elevator is off the scale...
    grid = [float(line.get("y1")) for line in ET.parse(chart).getroot().iter(f"{SVG}line") if line.get("class") == "grid"]
    assert {float(cy) for cy in tops} == {min(grid)}  # ...and sits on the top edge of the plot
    texts = panel_texts(chart)["evening"]
    assert f"{expected[1, 'round-robin'][0]:.0f} (off the scale)" in texts["labels"]  # once, though three lines pass there
    assert texts["labels"].count(f"{expected[1, 'round-robin'][0]:.0f} (off the scale)") == 1
    assert min(texts["y_ticks"]) == 0  # average total time from 0 (F5)


def test_the_load_experiment_raises_the_passengers_and_marks_each_schedulers_breaking_point(tmp_path):
    done = experiment(
        "load", "--pattern", "lunchtime", "--seeds", "2", "--loads", "10,40,80,120", "--duration", "60",
        "--floors", "10", "--elevators", "2", "--out-dir", str(tmp_path),
    )
    assert done.returncode == 0, done.stderr

    title = "Traffic: lunchtime, 10 to 120 passengers over 60 time steps, seeds 1-2 (2 elevators, 10 floors, capacity 10)"
    found = tables(done.stdout, title)
    assert list(found) == [f"{name}:" for name in SCHEDULER_NAMES]
    breaking, waits = {}, {}
    for name in SCHEDULER_NAMES:
        rows = []
        for load in (10, 40, 80, 120):
            summaries = [simulate(generate("lunchtime", load, 10, 60, seed), Config(elevators=2, floors=10), name).summary
                         for seed in (1, 2)]
            figures = [sum(getattr(s, f) for s in summaries) / 2 for f in ("wait_median", "wait_p95", "wait_p99")]
            rows.append([str(load), *(f"{value:.1f}" for value in figures)])
            waits[name, load] = figures
        assert [row[:4] for row in found[f"{name}:"]] == rows
        p95 = [float(row[2]) for row in rows]
        breaking[name] = next((load for load, value in zip((10, 40, 80, 120), p95) if value > 2 * p95[0]), None)
        marked = [row[0] for row in found[f"{name}:"] if row[4:] == ["<-", "breaking", "point"]]
        assert marked == ([str(breaking[name])] if breaking[name] else [])
    assert any(breaking.values())  # this traffic really breaks at least one scheduler
    summary_line = next(line for line in done.stdout.splitlines() if line.startswith("Breaking point"))
    assert summary_line == (
        "Breaking point (first load whose 95th percentile wait is more than twice its value at 10 passengers): "
        + ", ".join(f"{name} {breaking[name] or 'none'}" for name in SCHEDULER_NAMES)
    )

    # The chart: one panel per wait figure, passengers across, one line per scheduler; the breaking
    # point is labelled on the 95th percentile panel.
    panels = chart_points(tmp_path / "load.svg")
    assert list(panels) == ["lunchtime: median wait", "lunchtime: 95th percentile wait", "lunchtime: 99th percentile wait"]
    for figure, (title, points) in enumerate(panels.items()):
        assert list(points) == SCHEDULER_NAMES
        for name, line in points.items():
            assert [(float(p["data-x"]), float(p["data-y"])) for p in line] == [
                (load, pytest.approx(waits[name, load][figure], abs=1e-3)) for load in (10, 40, 80, 120)
            ]
    for name in SCHEDULER_NAMES:
        labels = [p["data-label"] for p in panels["lunchtime: 95th percentile wait"][name]]
        assert labels == ["breaking point" if load == breaking[name] else "" for load in (10, 40, 80, 120)]
    # Each breaking point is ringed, on the 95th percentile panel only; every panel's wait axis starts at 0.
    texts = panel_texts(tmp_path / "load.svg")
    broken = [
        (p["cx"], p["cy"]) for name in SCHEDULER_NAMES for p in panels["lunchtime: 95th percentile wait"][name]
        if p["data-label"] == "breaking point"
    ]
    assert sorted(texts["lunchtime: 95th percentile wait"]["rings"]) == sorted(broken)
    assert texts["lunchtime: median wait"]["rings"] == texts["lunchtime: 99th percentile wait"]["rings"] == []
    assert all(min(panel["y_ticks"]) == 0 for panel in texts.values())


def test_capacity_experiments_refuse_the_setting_they_vary(tmp_path):
    refused = experiment("elevators", "--elevators", "4", "--out-dir", str(tmp_path))
    assert refused.returncode == 2 and "experiment elevators tries 1 to 6 elevators: leave out --elevators" in refused.stderr
    refused = experiment("load", "--passengers", "50", "--out-dir", str(tmp_path))
    assert refused.returncode == 2 and "experiment load sets the passengers with --loads: leave out --passengers" in refused.stderr
    for bad in ("100,0", "0,100", "200,100", "100,100", "100,x", ""):
        refused = experiment("load", "--loads", bad, "--out-dir", str(tmp_path))
        assert refused.returncode == 2, bad
        assert "--loads must be whole numbers of passengers, 1 or more, in rising order" in refused.stderr, bad
    refused = experiment("weights", "--loads", "10,20", "--out-dir", str(tmp_path))
    assert refused.returncode == 2 and "--loads is for experiment load only" in refused.stderr


@pytest.mark.parametrize(
    "series, expected",
    [
        ([(100, 50), (200, 90), (300, 101), (400, 300)], 300),  # 101 > 2 x 50
        ([(100, 50), (200, 100), (300, 100.5)], 300),  # exactly twice is not more than twice
        ([(100, 50), (200, 120), (300, 80)], 200),  # the first, even if a later load comes back down
        ([(100, 50), (200, 99), (300, 100)], None),  # never more than twice: none
        ([(100, 0), (200, 0.5)], 200),  # anything above 0 is more than twice 0
    ],
)
def test_the_breaking_point_is_the_first_load_whose_95th_percentile_wait_more_than_doubles(series, expected):
    from elevator.experiments import breaking_point

    assert breaking_point(series) == expected


def test_without_options_the_experiments_use_300_passengers_and_loads_of_100_to_600_in_3_elevators(tmp_path):
    # One pattern and one seed keep these runs short; everything else is the default (F1, F6).
    def run(name):
        done = experiment(name, "--pattern", "lunchtime", "--seeds", "1", "--out-dir", str(tmp_path))
        assert done.returncode == 0, done.stderr
        return done.stdout

    assert "Traffic: lunchtime, 300 passengers over 1800 time steps, seed 1 (3 elevators, 60 floors, capacity 10)" in run("weights")
    out = run("load")
    title = "Traffic: lunchtime, 100 to 600 passengers over 1800 time steps, seed 1 (3 elevators, 60 floors, capacity 10)"
    assert [row[0] for row in tables(out, title)["lowest-added-time:"]] == ["100", "200", "300", "400", "500", "600"]
