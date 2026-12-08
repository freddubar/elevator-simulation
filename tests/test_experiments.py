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
