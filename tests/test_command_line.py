"""The command line, once: the brief's sample with default settings; and the paired t-test `compare --seeds` prints,
checked against Student's t."""

import csv
import math
import re
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

BRIEF_SAMPLE = """time,id,source,dest
0,passenger1,1,51
0,passenger2,1,37
10,passenger3,20,1
"""


def test_brief_sample_writes_both_logs_and_prints_the_required_summary(tmp_path):
    requests = tmp_path / "requests.csv"
    requests.write_text(BRIEF_SAMPLE)
    out = tmp_path / "out"

    done = subprocess.run(
        [sys.executable, "-m", "elevator", "run", str(requests), "--out-dir", str(out)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )

    # Default scheduler, Lowest Added Time: passenger1 -> E1, passenger2 -> E2 (riding with passenger1
    # would add a stop to their trip), passenger3 -> E3 (idle at floor 1 until time 10).
    # Waits 1, 1, 20; totals 52, 38, 40.
    assert "Scheduler: lowest-added-time" in done.stdout
    assert "Wait time:  min 1, max 20, average 7.33, median 1, 95th percentile 20, 99th percentile 20" in done.stdout
    assert "Total time: min 38, max 52, average 43.33, median 40, 95th percentile 52, 99th percentile 52" in done.stdout
    assert "Left behind: 0 times" in done.stdout
    assert "Best possible average total: 37.00 (each passenger with their own elevator); this run: 1.17x" in done.stdout
    assert "  E3: carried 1, idle 23.1% of the time" in done.stdout  # idle steps 0-9 and 50-51: 12 of 52
    assert "Slowest passengers:\n  passenger1: total 52\n  passenger3: total 40\n  passenger2: total 38" in done.stdout

    positions = list(csv.reader((out / "positions.csv").open()))
    assert positions[0] == ["time", "E1", "E2", "E3"]
    assert positions[1] == ["0", "1", "1", "1"]
    assert positions[-1] == ["52", "51", "37", "1"]
    assert len(positions) == 1 + 53  # header, then times 0 to 52

    events = list(csv.reader((out / "events.csv").open()))
    assert events[0] == ["time", "passenger", "event", "elevator", "floor"]
    assert ["30", "passenger3", "boarded", "E3", "20"] in events
    assert sorted(e[2] for e in events[1:]) == ["arrived"] * 3 + ["assigned"] * 3 + ["boarded"] * 3


def test_a_messy_file_runs_its_good_rows_and_lists_bad_rows_by_their_place_after_the_header(tmp_path):
    # Saved by a spreadsheet: byte-order mark, spaces in the header, a blank line, an extra value.
    requests = tmp_path / "requests.csv"
    requests.write_text(
        "\ufefftime, id, source, dest\n"
        "0,passenger1,1,51\n"
        "\n"
        "0,passenger2,1,37,extra\n"
        "0,passenger2,1,37\n"
        "10,passenger3,20,1\n",
        encoding="utf-8",
    )

    done = subprocess.run(
        [sys.executable, "-m", "elevator", "run", str(requests), "--out-dir", str(tmp_path / "out")],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )

    assert "Total time: min 38, max 52, average 43.33" in done.stdout  # same as the clean sample
    assert "  row 3 (0,passenger2,1,37,extra): expected 4 values (time, id, source, dest), got 5" in done.stdout


def test_a_file_without_the_brief_header_is_refused_with_a_message(tmp_path):
    requests = tmp_path / "requests.csv"
    requests.write_text("time,id,source\n0,passenger1,1\n")

    done = subprocess.run(
        [sys.executable, "-m", "elevator", "run", str(requests), "--out-dir", str(tmp_path / "out")],
        cwd=ROOT, capture_output=True, text=True,
    )

    assert done.returncode == 2
    assert "the first line must be the header time,id,source,dest" in done.stderr


def test_a_missing_or_unreadable_file_is_refused_with_a_message(tmp_path):
    done = subprocess.run(
        [sys.executable, "-m", "elevator", "run", str(tmp_path / "nowhere.csv")],
        cwd=ROOT, capture_output=True, text=True,
    )

    assert done.returncode == 2
    assert "cannot read" in done.stderr and "nowhere.csv" in done.stderr

    too_long = tmp_path / "too_long.csv"
    too_long.write_text("time,id,source,dest\n0," + "x" * 200_000 + ",1,5\n")
    done = subprocess.run(
        [sys.executable, "-m", "elevator", "run", str(too_long)], cwd=ROOT, capture_output=True, text=True
    )
    assert done.returncode == 2
    assert "cannot read" in done.stderr


def test_the_scheduler_is_chosen_by_name_and_an_unknown_name_is_refused(tmp_path):
    requests = tmp_path / "requests.csv"
    requests.write_text(BRIEF_SAMPLE)

    def run_with(name):
        return subprocess.run(
            [sys.executable, "-m", "elevator", "run", str(requests), "--scheduler", name,
             "--out-dir", str(tmp_path / name)],
            cwd=ROOT, capture_output=True, text=True,
        )

    for name in ("lowest-added-time", "nearest-car", "round-robin"):
        done = run_with(name)
        assert done.returncode == 0, done.stderr
        assert f"Scheduler: {name}" in done.stdout
    unknown = run_with("fastest")
    assert unknown.returncode == 2
    assert "invalid choice: 'fastest'" in unknown.stderr


def test_the_summary_shows_a_median_between_two_values_and_idle_shares_without_rounding_to_100(tmp_path):
    # Round Robin: Anna 1 -> 5 (total 6) and Ben 1 -> 2 (total 3): the median total is 4.5.
    two = tmp_path / "two.csv"
    two.write_text("time,id,source,dest\n0,anna,1,5\n0,ben,1,2\n")
    # Cleo calls at 1000 and rides one floor: E1 is idle for 1000 of the run's 1003 steps (99.7%).
    late = tmp_path / "late.csv"
    late.write_text("time,id,source,dest\n1000,cleo,1,2\n")

    def summary(path, *options):
        return subprocess.run(
            [sys.executable, "-m", "elevator", "run", str(path), *options, "--out-dir", str(tmp_path / path.stem)],
            cwd=ROOT, capture_output=True, text=True, check=True,
        ).stdout

    assert "Total time: min 3, max 6, average 4.50, median 4.5, 95th percentile 6" in summary(
        two, "--elevators", "2", "--scheduler", "round-robin"
    )
    assert "  E1: carried 1, idle 99.7% of the time" in summary(late, "--elevators", "1")

    # One elevator of capacity 1 and 101 people at floor 1 going to floor 2: the k-th to board
    # (k = 0..100) boards at 1 + 4k and arrives at 3 + 4k. Waits 1..401 (average and median 201),
    # totals 3..403; nearest rank: the 95th percentile is the 96th value, the 99th the 100th.
    queue = tmp_path / "queue.csv"
    queue.write_text("time,id,source,dest\n" + "".join(f"0,p{i},1,2\n" for i in range(101)))
    out = summary(queue, "--elevators", "1", "--capacity", "1", "--scheduler", "round-robin")
    assert "Wait time:  min 1, max 401, average 201.00, median 201, 95th percentile 381, 99th percentile 397" in out
    assert "Total time: min 3, max 403, average 203.00, median 203, 95th percentile 383, 99th percentile 399" in out


def test_compare_runs_every_scheduler_on_the_same_requests(tmp_path):
    from elevator.simulation import Config, simulate
    from elevator.traffic import generate

    def compare(*args):
        return subprocess.run(
            [sys.executable, "-m", "elevator", "compare", *args, "--out-dir", str(tmp_path / "out")],
            cwd=ROOT, capture_output=True, text=True, check=True,
        ).stdout

    # A generated pattern: each row matches running that scheduler on the same generated requests.
    out = compare("--pattern", "morning", "--passengers", "40", "--duration", "300", "--seed", "3")
    assert "Traffic: morning, 40 passengers over 300 time steps, seed 3" in out
    assert re.split(r"\s{2,}", out.splitlines()[1]) == [
        "scheduler", "avg wait", "p95 wait", "avg total", "vs best", "p95 total", "max total", "left behind",
    ]
    requests = generate("morning", passengers=40, floors=60, duration=300, seed=3)
    for name in ("lowest-added-time", "nearest-car", "round-robin"):
        s = simulate(requests, Config(), name).summary
        line = next(line for line in out.splitlines() if line.startswith(name))
        assert line.split()[1:] == [
            f"{s.wait_average:.2f}", str(s.wait_p95), f"{s.total_average:.2f}",
            f"{s.total_average / s.best_possible_average:.2f}x", str(s.total_p95), str(s.total_max), str(s.left_behind),
        ]
    ideal = simulate(requests, Config(), "round-robin").summary.best_possible_average
    assert f"Best possible average total: {ideal:.2f} (each passenger with their own elevator)" in out

    # A CSV file: the brief's sample.
    requests_file = tmp_path / "requests.csv"
    requests_file.write_text(BRIEF_SAMPLE)
    out = compare(str(requests_file))
    assert f"Requests: {requests_file}" in out
    assert next(line for line in out.splitlines() if line.startswith("lowest-added-time")).split()[1:] == [
        "7.33", "20", "43.33", "1.17x", "52", "52", "0",
    ]

    # No input: all three patterns, one table each.
    out = compare("--passengers", "20", "--duration", "200")
    assert [line.split(",")[0] for line in out.splitlines() if line.startswith("Traffic:")] == [
        "Traffic: morning", "Traffic: evening", "Traffic: lunchtime",
    ]


def test_compare_on_a_file_says_how_many_rows_were_skipped_and_refuses_traffic_options(tmp_path):
    requests_file = tmp_path / "requests.csv"
    requests_file.write_text(BRIEF_SAMPLE + "0,bad,5,5\n0,passenger1,2,3\n")

    done = subprocess.run(
        [sys.executable, "-m", "elevator", "compare", str(requests_file), "--out-dir", str(tmp_path / "out")],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert done.returncode == 0, done.stderr
    assert "Skipped rows: 2 (run it with `python -m elevator run` to see why)" in done.stdout

    all_bad = tmp_path / "all_bad.csv"
    all_bad.write_text("time,id,source,dest\n0,bad,5,5\n")
    done = subprocess.run(
        [sys.executable, "-m", "elevator", "compare", str(all_bad), "--out-dir", str(tmp_path / "out")],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert done.returncode == 0, done.stderr
    assert next(line for line in done.stdout.splitlines() if line.startswith("round-robin")).split() == [
        "round-robin", "-", "-", "-", "-", "-", "-", "-",
    ]
    assert "Skipped rows: 1" in done.stdout

    mixed = subprocess.run(
        [sys.executable, "-m", "elevator", "compare", str(requests_file), "--pattern", "morning"],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert mixed.returncode == 2
    assert "use a CSV file or the traffic options (--pattern, --passengers, --duration, --seed, --seeds), not both" in mixed.stderr


def test_compare_over_many_seeds_summarises_each_scheduler_across_the_runs():
    from elevator.simulation import Config, simulate
    from elevator.traffic import generate

    # The brief's summary statistics (min, max and average wait and total) over the runs (#147): the averages and the
    # worst of each run averaged over the runs, and the shortest wait and total in any run on a line below.
    out = subprocess.run(
        [sys.executable, "-m", "elevator", "compare", "--pattern", "evening", "--passengers", "20",
         "--duration", "150", "--seeds", "4", "--capacity", "2"],  # room for 2, so people are left behind
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout

    assert "Traffic: evening, 20 passengers over 150 time steps, seeds 1-4" in out
    assert re.split(r"\s{2,}", out.splitlines()[1]) == [
        "scheduler", "avg wait", "avg in elevator", "avg total", "worst wait", "worst total", "vs best", "best in",
    ]
    names = ("lowest-added-time", "nearest-car", "round-robin")
    runs = [{name: simulate(generate("evening", 20, 60, 150, seed), Config(capacity=2), name).summary for name in names}
            for seed in (1, 2, 3, 4)]
    assert all(sum(run[name].left_behind for run in runs) > 0 for name in names)
    best_possible = sum(run["round-robin"].best_possible_average for run in runs) / 4
    shortest, middle = [], []
    for name in names:
        summaries = [run[name] for run in runs]
        wait, total = (sum(s.wait_average for s in summaries) / 4, sum(s.total_average for s in summaries) / 4)
        best_in = sum(run[name].total_average == min(s.total_average for s in run.values()) for run in runs)
        line = next(line for line in out.splitlines() if line.startswith(name))
        assert line.split()[1:] == [
            f"{wait:.2f}", f"{total - wait:.2f}", f"{total:.2f}", f"{sum(s.wait_max for s in summaries) / 4:.1f}",
            f"{sum(s.total_max for s in summaries) / 4:.1f}", f"{total / best_possible:.2f}x", str(best_in), "of", "4",
        ]
        shortest.append(f"{name} {min(s.wait_min for s in summaries)} and {min(s.total_min for s in summaries)}")
        middle.append(f"{name} {sum(s.wait_median for s in summaries) / 4:.1f} and {sum(s.left_behind for s in summaries) / 4:.1f}")
    assert f"Shortest wait and total in any run: {', '.join(shortest)}" in out
    assert f"Median wait and times left behind, averaged over the runs: {', '.join(middle)}" in out
    assert (
        f"Best possible average total: {best_possible:.2f} (each passenger with their own elevator; average of the 4 runs)"
        in out
    )
    # #155: a paired t-test of the first scheduler against each other one, run by run on the same passengers; 3.182 is
    # Student's t for 95% with 3 degrees of freedom, from the printed tables, and with 3 degrees of freedom the two-sided
    # p is 1 - 2/pi x (a + sin a cos a), a = atan(t / sqrt 3) (Abramowitz and Stegun 26.7.3). Here p is 0.068 and 0.033.
    for other in names[1:]:
        gaps = [run[other].total_average - run["lowest-added-time"].total_average for run in runs]
        gap, error = statistics.fmean(gaps), statistics.stdev(gaps) / 2
        angle = math.atan(gap / error / math.sqrt(3))
        p = 1 - 2 / math.pi * (angle + math.sin(angle) * math.cos(angle))
        assert (
            f"Paired t-test, lowest-added-time against {other}: average total {gap:.2f} shorter per run, "
            f"95% confidence interval {gap - 3.182 * error:.2f} to {gap + 3.182 * error:.2f}, t = {gap / error:.2f} "
            f"with 3 degrees of freedom, p = {p:.3f}"
        ) in out.splitlines()


def test_compare_over_many_seeds_starts_at_the_chosen_seed_counts_ties_and_checks_its_options(tmp_path):
    def compare(*args):
        return subprocess.run([sys.executable, "-m", "elevator", "compare", *args], cwd=ROOT, capture_output=True, text=True)

    # Starts at --seed: seeds 4 and 5, all three patterns when none is named.
    out = compare("--passengers", "1", "--duration", "10", "--seed", "4", "--seeds", "2").stdout
    assert [line.split(" (")[0] for line in out.splitlines() if line.startswith("Traffic:")] == [
        f"Traffic: {pattern}, 1 passengers over 10 time steps, seeds 4-5" for pattern in ("morning", "evening", "lunchtime")
    ]
    # One run gives no paired t-test (#155): it needs at least 2 runs to see how much the gap varies.
    single = compare("--passengers", "20", "--duration", "150", "--seeds", "1")
    assert single.returncode == 0 and "Paired t-test" not in single.stdout
    # One passenger: every scheduler gives the same time, so each is counted best in both runs.
    assert [line.split()[-3:] for line in out.splitlines() if line.startswith(("lowest", "nearest", "round"))] == [
        ["2", "of", "2"]
    ] * 9

    refused = compare("--seeds", "0")
    assert refused.returncode == 2 and "--seeds must be at least 1" in refused.stderr
    requests_file = tmp_path / "requests.csv"
    requests_file.write_text(BRIEF_SAMPLE)
    with_file = compare(str(requests_file), "--seeds", "3")
    assert with_file.returncode == 2 and "not both" in with_file.stderr


# Eight people ride E1 from floor 1 to 30; at time 5 Dan calls from floor 7 to 9. Weight 1 sends him to
# idle E2 (arrives 15) to spare the eight two stops; weight 0 counts only his own time: E1 (arrives 11).
# Worked out step by step in test_simulation.py (test_the_weight_decides_whether_the_delay_to_others_counts).
CROWDED = "time,id,source,dest\n" + "".join(f"0,p{i},1,30\n" for i in range(1, 9)) + "5,dan,7,9\n"


def test_run_takes_the_fairness_weight_for_lowest_added_time_and_refuses_it_elsewhere(tmp_path):
    requests = tmp_path / "crowded.csv"
    requests.write_text(CROWDED)

    def run(*options):
        return subprocess.run(
            [sys.executable, "-m", "elevator", "run", str(requests), "--elevators", "2", *options,
             "--out-dir", str(tmp_path / "out")],
            cwd=ROOT, capture_output=True, text=True,
        )

    def dan_arrives():
        events = list(csv.reader((tmp_path / "out" / "events.csv").open()))
        return next(e for e in events if e[1:3] == ["dan", "arrived"])

    done = run("--weight", "0")
    assert done.returncode == 0, done.stderr
    assert "Scheduler: lowest-added-time (weight 0)" in done.stdout
    assert dan_arrives() == ["11", "dan", "arrived", "E1", "9"]
    done = run("--weight", "0.5")
    assert "Scheduler: lowest-added-time (weight 0.5)" in done.stdout
    assert dan_arrives() == ["15", "dan", "arrived", "E2", "9"]
    done = run()
    assert "Scheduler: lowest-added-time\n" in done.stdout
    assert dan_arrives() == ["15", "dan", "arrived", "E2", "9"]

    for bad in ("-1", "nan", "inf", "many"):
        refused = run("--weight", bad)
        assert refused.returncode == 2 and "--weight" in refused.stderr, bad
    assert "the weight must be a number 0 or more" in run("--weight", "-1").stderr
    elsewhere = run("--scheduler", "nearest-car", "--weight", "2")
    assert elsewhere.returncode == 2
    assert "--weight applies to lowest-added-time only" in elsewhere.stderr


def test_compare_runs_lowest_added_time_with_the_chosen_weight(tmp_path):
    from elevator.schedulers import LowestAddedTime
    from elevator.simulation import Config, simulate
    from elevator.traffic import generate

    def compare(*args):
        return subprocess.run(
            [sys.executable, "-m", "elevator", "compare", *args], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout

    requests = tmp_path / "crowded.csv"
    requests.write_text(CROWDED)
    out = compare(str(requests), "--elevators", "2", "--weight", "0")
    rows = list(csv.reader(CROWDED.splitlines()))[1:]
    s = simulate(rows, Config(elevators=2), LowestAddedTime(weight=0)).summary
    line = next(line for line in out.splitlines() if line.startswith("lowest-added-time (weight 0)"))
    assert line.split()[3:5] == [f"{s.wait_average:.2f}", str(s.wait_p95)]
    assert s.wait_average != simulate(rows, Config(elevators=2)).summary.wait_average  # the weight changed the row
    # The other schedulers have no weight: their rows are what they are without --weight.
    for name in ("nearest-car", "round-robin"):
        s = simulate(rows, Config(elevators=2), name).summary
        line = next(line for line in out.splitlines() if line.startswith(name + "  "))
        assert line.split()[1:3] == [f"{s.wait_average:.2f}", str(s.wait_p95)]

    out = compare("--pattern", "evening", "--passengers", "20", "--duration", "150", "--seeds", "2", "--weight", "4")
    averages = [
        simulate(generate("evening", 20, 60, 150, seed), Config(), LowestAddedTime(weight=4)).summary.total_average
        for seed in (1, 2)
    ]
    line = next(line for line in out.splitlines() if line.startswith("lowest-added-time (weight 4)"))  # avg total: the 3rd figure
    assert line.split()[5] == f"{sum(averages) / 2:.2f}"
    for name in ("nearest-car", "round-robin"):
        averages = [simulate(generate("evening", 20, 60, 150, seed), Config(), name).summary.total_average for seed in (1, 2)]
        line = next(line for line in out.splitlines() if line.startswith(name + "  "))
        assert line.split()[3] == f"{sum(averages) / 2:.2f}"


def test_run_takes_call_history_for_lowest_added_time_and_nearest_car_and_refuses_it_for_round_robin(tmp_path):
    requests = tmp_path / "crowded.csv"
    requests.write_text(CROWDED)

    def run(*options):
        return subprocess.run(
            [sys.executable, "-m", "elevator", "run", str(requests), "--elevators", "2", *options,
             "--out-dir", str(tmp_path / "out")],
            cwd=ROOT, capture_output=True, text=True,
        )

    done = run("--call-history")
    assert done.returncode == 0, done.stderr
    assert "Scheduler: lowest-added-time (call history)\n" in done.stdout
    assert "Scheduler: lowest-added-time (weight 0.5, call history)\n" in run("--weight", "0.5", "--call-history").stdout
    assert "Scheduler: nearest-car (call history)\n" in run("--scheduler", "nearest-car", "--call-history").stdout
    refused = run("--scheduler", "round-robin", "--call-history")
    assert refused.returncode == 2
    assert "--call-history applies to lowest-added-time and nearest-car only" in refused.stderr


def test_compare_runs_lowest_added_time_and_nearest_car_with_call_history_and_round_robin_as_usual():
    from elevator.schedulers import scheduler_named
    from elevator.simulation import Config, simulate
    from elevator.traffic import generate

    out = subprocess.run(
        [sys.executable, "-m", "elevator", "compare", "--pattern", "evening", "--passengers", "60", "--duration", "300",
         "--seeds", "2", "--call-history"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout

    def average(name, call_history):
        return sum(
            simulate(generate("evening", 60, 60, 300, seed), Config(), scheduler_named(name, call_history=call_history))
            .summary.total_average for seed in (1, 2)
        ) / 2

    for name in ("lowest-added-time", "nearest-car"):
        line = next(line for line in out.splitlines() if line.startswith(f"{name} (call history)"))
        assert line.split()[5] == f"{average(name, True):.2f}"
        assert average(name, True) != average(name, False)  # call history changed the row
    line = next(line for line in out.splitlines() if line.startswith("round-robin  "))
    assert line.split()[3] == f"{average('round-robin', False):.2f}"


def test_the_paired_t_test_gives_students_p_values():
    # Two-sided p at Student's 95% points for 1, 2, 4, 9 and 49 degrees of freedom (any statistics table), and at t = 0.
    from elevator_tools.comparison import two_sided_p

    for t, df in ((12.706, 1), (4.303, 2), (2.776, 4), (2.262, 9), (2.010, 49)):
        assert abs(two_sided_p(t, df) - 0.05) < 0.0002, df
    assert two_sided_p(0, 9) == 1 and two_sided_p(-2.262, 9) == two_sided_p(2.262, 9)
