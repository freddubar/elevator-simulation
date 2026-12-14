"""The experiments command (`python -m elevator experiment ...`): tables over many runs.

Tested through the command line: each figure must match running `simulate` on each seed's requests.
"""

import subprocess
import sys
from pathlib import Path

import pytest

from elevator.schedulers import LowestAddedTime, NearestCar
from elevator.simulation import Config, simulate
from elevator.traffic import generate

ROOT = Path(__file__).resolve().parent.parent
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


def test_the_weights_experiment_runs_each_weight_on_each_seeds_requests():
    done = experiment(
        "weights", "--pattern", "lunchtime", "--seeds", "3", "--passengers", "120", "--duration", "300",
        "--floors", "12", "--elevators", "2",
    )
    assert done.returncode == 0, done.stderr

    title = "Traffic: lunchtime, 120 passengers over 300 time steps, seeds 1-3 (2 elevators, 12 floors, capacity 10)"
    header, rows = table(done.stdout, title)
    assert [cell.strip() for cell in header if cell.strip()] == ["weight", "avg total", "p95 wait", "p99 wait", "worst wait"]
    config = Config(elevators=2, floors=12)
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
    # The weight changes something on this traffic, so the rows are not all one run repeated; and with
    # over 100 passengers the 99th percentile is not simply the worst wait.
    assert len({tuple(cells[1:]) for cells in rows}) > 1
    assert all(cells[3] != cells[4] for cells in rows)



def test_the_weights_experiment_covers_every_traffic_pattern_by_default():
    done = experiment("weights", "--seeds", "1", "--passengers", "5", "--duration", "30")
    assert done.returncode == 0, done.stderr

    assert [line.split(",")[0] for line in done.stdout.splitlines() if line.startswith("Traffic:")] == [
        "Traffic: morning", "Traffic: evening", "Traffic: lunchtime",
    ]
    assert "seed 1 (" in done.stdout  # one seed: "seed 1", not "seeds 1-1"


def test_the_experiments_refuse_settings_they_cannot_run():
    refused = experiment("weights", "--seeds", "0")
    assert refused.returncode == 2 and "--seeds must be at least 1" in refused.stderr
    refused = experiment("weights", "--passengers", "0")
    assert refused.returncode == 2 and "passengers must be at least 1" in refused.stderr
    refused = experiment("speed")
    assert refused.returncode == 2 and "invalid choice: 'speed'" in refused.stderr


def test_the_experiments_default_to_10_seeds_of_1800_steps_in_the_default_building():
    # Only the number of passengers and the pattern are set, so the other settings are the defaults (F1).
    done = experiment("weights", "--pattern", "morning", "--passengers", "2")
    assert done.returncode == 0, done.stderr

    assert "Traffic: morning, 2 passengers over 1800 time steps, seeds 1-10 (3 elevators, 60 floors, capacity 10)" in done.stdout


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


def test_the_elevators_experiment_runs_every_scheduler_with_1_to_6_elevators_on_each_seeds_requests():
    done = experiment(
        "elevators", "--pattern", "evening", "--seeds", "2", "--passengers", "40", "--duration", "150",
        "--floors", "15",
    )
    assert done.returncode == 0, done.stderr

    found = tables(done.stdout, "Traffic: evening, 40 passengers over 150 time steps, seeds 1-2 (1-6 elevators, 15 floors, capacity 10)")
    assert list(found) == ["Average total time:", "95th percentile wait:", "Worst wait:"]
    expected = {}
    for count in range(1, 7):
        for name in SCHEDULER_NAMES:
            summaries = [simulate(generate("evening", 40, 15, 150, seed), Config(elevators=count, floors=15), name).summary
                         for seed in (1, 2)]
            expected[count, name] = [sum(getattr(s, f) for s in summaries) / 2 for f in ("total_average", "wait_p95", "wait_max")]
    assert found["Average total time:"] == [
        [str(count), *(f"{expected[count, name][0]:.2f}" for name in SCHEDULER_NAMES)] for count in range(1, 7)
    ]
    assert found["95th percentile wait:"] == [
        [str(count), *(f"{expected[count, name][1]:.1f}" for name in SCHEDULER_NAMES)] for count in range(1, 7)
    ]
    assert found["Worst wait:"] == [  # each run's longest wait, averaged over the runs (#147)
        [str(count), *(f"{expected[count, name][2]:.1f}" for name in SCHEDULER_NAMES)] for count in range(1, 7)
    ]


def test_the_load_experiment_raises_the_passengers_and_marks_each_schedulers_breaking_point():
    done = experiment(
        "load", "--pattern", "lunchtime", "--seeds", "2", "--loads", "10,40,80,120", "--duration", "60",
        "--floors", "10", "--elevators", "2",
    )
    assert done.returncode == 0, done.stderr

    title = "Traffic: lunchtime, 10 to 120 passengers over 60 time steps, seeds 1-2 (2 elevators, 10 floors, capacity 10)"
    found = tables(done.stdout, title)
    assert list(found) == [f"{name}:" for name in SCHEDULER_NAMES]
    breaking = {}
    for name in SCHEDULER_NAMES:
        rows = []
        for load in (10, 40, 80, 120):
            summaries = [simulate(generate("lunchtime", load, 10, 60, seed), Config(elevators=2, floors=10), name).summary
                         for seed in (1, 2)]
            figures = [sum(getattr(s, f) for s in summaries) / 2 for f in ("wait_median", "wait_p95", "wait_p99", "wait_max")]
            rows.append([str(load), *(f"{value:.1f}" for value in figures)])
        assert [row[:5] for row in found[f"{name}:"]] == rows  # the last, the worst wait (#147)
        p95 = [float(row[2]) for row in rows]
        breaking[name] = next((load for load, value in zip((10, 40, 80, 120), p95) if value > 2 * p95[0]), None)
        marked = [row[0] for row in found[f"{name}:"] if row[5:] == ["<-", "breaking", "point"]]
        assert marked == ([str(breaking[name])] if breaking[name] else [])
    assert any(breaking.values())  # this traffic really breaks at least one scheduler
    summary_line = next(line for line in done.stdout.splitlines() if line.startswith("Breaking point"))
    assert summary_line == (
        "Breaking point (first load whose 95th percentile wait is more than twice its value at 10 passengers): "
        + ", ".join(f"{name} {breaking[name] or 'none'}" for name in SCHEDULER_NAMES)
    )



def test_the_sky_lobby_experiment_runs_lowest_added_time_with_3_and_6_elevators_without_and_with_a_sky_lobby():
    done = experiment(
        "sky-lobby", "--pattern", "morning", "--seeds", "2", "--passengers", "40", "--duration", "150", "--floors", "15",
    )
    assert done.returncode == 0, done.stderr

    assert "Lowest Added Time without and with a sky lobby at floor 7 (express, low and high elevators in thirds)." in done.stdout
    found = tables(done.stdout, "Traffic: morning, 40 passengers over 150 time steps, seeds 1-2 (3 and 6 elevators, 15 floors, capacity 10)")
    assert list(found) == ["Average total time:", "95th percentile wait:", "Worst wait:"]
    expected = {}
    for count in (3, 6):
        for sky_lobby in (None, 7):
            config = Config(elevators=count, floors=15, sky_lobby=sky_lobby)
            summaries = [simulate(generate("morning", 40, 15, 150, seed), config, LowestAddedTime()).summary for seed in (1, 2)]
            expected[count, sky_lobby] = [sum(getattr(s, f) for s in summaries) / 2 for f in ("total_average", "wait_p95", "wait_max")]
    assert found["Average total time:"] == [
        [str(count), f"{expected[count, None][0]:.2f}", f"{expected[count, 7][0]:.2f}"] for count in (3, 6)
    ]
    assert found["95th percentile wait:"] == [
        [str(count), f"{expected[count, None][1]:.1f}", f"{expected[count, 7][1]:.1f}"] for count in (3, 6)
    ]
    assert found["Worst wait:"] == [
        [str(count), f"{expected[count, None][2]:.1f}", f"{expected[count, 7][2]:.1f}"] for count in (3, 6)
    ]
    header = done.stdout.splitlines()[done.stdout.splitlines().index("Average total time:") + 1].split()
    assert header == ["elevators", "without", "with", "sky", "lobby"]


def test_the_sky_lobby_floor_can_be_chosen_and_is_checked():
    done = experiment("sky-lobby", "--pattern", "evening", "--seeds", "1", "--passengers", "20", "--duration", "60",
                      "--floors", "15", "--sky-lobby", "10")
    assert done.returncode == 0, done.stderr
    assert "with a sky lobby at floor 10 " in done.stdout
    done = experiment("sky-lobby", "--pattern", "morning", "--seeds", "1", "--passengers", "5", "--duration", "20", "--floors", "4")
    assert done.returncode == 0, done.stderr
    assert "with a sky lobby at floor 3 " in done.stdout  # half of 4 floors is 2: at least 3, so low elevators get 1 and 2
    refused = experiment("sky-lobby", "--floors", "15", "--sky-lobby", "15")
    assert refused.returncode == 2 and "a sky lobby needs at least 3 elevators and a floor from 3 to one below the top" in refused.stderr
    refused = experiment("sky-lobby", "--elevators", "4")
    assert refused.returncode == 2 and "experiment sky-lobby tries 3 and 6 elevators: leave out --elevators" in refused.stderr
    refused = experiment("weights", "--sky-lobby", "30")
    assert refused.returncode == 2 and "--sky-lobby is for experiments sky-lobby and call-history only" in refused.stderr


def test_capacity_experiments_refuse_the_setting_they_vary():
    refused = experiment("elevators", "--elevators", "4")
    assert refused.returncode == 2 and "experiment elevators tries 1 to 6 elevators: leave out --elevators" in refused.stderr
    refused = experiment("load", "--passengers", "50")
    assert refused.returncode == 2 and "experiment load sets the passengers with --loads: leave out --passengers" in refused.stderr
    for bad in ("100,0", "0,100", "200,100", "100,100", "100,x", ""):
        refused = experiment("load", "--loads", bad)
        assert refused.returncode == 2, bad
        assert "--loads must be whole numbers of passengers, 1 or more, in rising order" in refused.stderr, bad
    refused = experiment("weights", "--loads", "10,20")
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
    from elevator_tools.experiments import breaking_point

    assert breaking_point(series) == expected


def test_without_options_the_experiments_use_300_passengers_and_loads_of_100_to_600_in_3_elevators():
    # One pattern and one seed keep these runs short; everything else is the default (F1, F6).
    def run(name):
        done = experiment(name, "--pattern", "lunchtime", "--seeds", "1")
        assert done.returncode == 0, done.stderr
        return done.stdout

    assert "Traffic: lunchtime, 300 passengers over 1800 time steps, seed 1 (3 elevators, 60 floors, capacity 10)" in run("weights")
    out = run("load")
    title = "Traffic: lunchtime, 100 to 600 passengers over 1800 time steps, seed 1 (3 elevators, 60 floors, capacity 10)"
    assert [row[0] for row in tables(out, title)["lowest-added-time:"]] == ["100", "200", "300", "400", "500", "600"]


@pytest.mark.slow
def test_the_call_history_experiment_runs_each_share_for_both_schedulers_on_the_tuning_seeds_and_on_seeds_kept_for_checking():
    done = experiment(
        "call-history", "--pattern", "evening", "--seeds", "3", "--passengers", "150", "--duration", "300",
        "--floors", "20", "--elevators", "3",
    )
    assert done.returncode == 0, done.stderr

    config = Config(elevators=3, floors=20)
    for first in (1, 21):
        title = f"Traffic: evening, 150 passengers over 300 time steps, seeds {first}-{first + 2} (3 elevators, 20 floors"
        found = tables(done.stdout, title)
        assert list(found) == ["lowest-added-time:", "nearest-car:"]
        for name, scheduler in (("lowest-added-time", LowestAddedTime), ("nearest-car", NearestCar)):
            runs = {
                share: [simulate(generate("evening", 150, 20, 300, seed), config, scheduler(next_callers_share=share)).summary
                       for seed in range(first, first + 3)]
                for share in (0, 0.05, 0.1, 0.15, 1)
            }
            rows = found[f"{name}:"]
            for (share, summaries), cells in zip(runs.items(), rows, strict=True):
                def mean(figure):
                    return sum(getattr(s, figure) for s in summaries) / 3

                faster = sum(s.total_average < s0.total_average for s, s0 in zip(summaries, runs[0]))
                assert cells == [
                    f"{share:g}", f"{mean('total_average'):.2f}", f"{mean('wait_p95'):.1f}", f"{mean('wait_max'):.1f}",
                    f"{faster}/3",
                ]
            assert len({tuple(cells[1:4]) for cells in rows}) > 1  # the share changes something on this traffic
    lines = done.stdout.splitlines()
    assert lines[lines.index("lowest-added-time:") + 1].split() == [
        "next", "callers", "avg", "total", "p95", "wait", "worst", "wait", "faster", "than", "0"]


def test_the_call_history_experiment_can_run_a_building_with_a_sky_lobby():
    done = experiment(
        "call-history", "--pattern", "morning", "--seeds", "2", "--passengers", "80", "--duration", "200",
        "--floors", "20", "--elevators", "3", "--sky-lobby", "10",
    )
    assert done.returncode == 0, done.stderr

    config = Config(elevators=3, floors=20, sky_lobby=10)
    rows = tables(done.stdout, "Traffic: morning, 80 passengers over 200 time steps, seeds 1-2 (3 elevators, 20 floors")
    for share, cells in zip((0, 0.05, 0.1, 0.15, 1), rows["lowest-added-time:"], strict=True):
        summaries = [
            simulate(generate("morning", 80, 20, 200, seed), config, LowestAddedTime(next_callers_share=share)).summary
            for seed in (1, 2)
        ]
        assert cells[1] == f"{sum(s.total_average for s in summaries) / 2:.2f}"
