"""Formatting only: the summary text and the two log files (assumption D3)."""

import csv
from pathlib import Path

from elevator.simulation import Config, SimulationResult
from elevator_tools.comparison import AcrossRuns, PairedTest
from elevator_tools.experiments import ELEVATOR_COUNTS, SKY_LOBBY_COUNTS, Figures, Line, Traffic

# Each scheduler's name in words, capitalised (Fred, #157), for pages and charts; tables print the command-line value.
SCHEDULER_NAMES = {"lowest-added-time": "Lowest Added Time", "nearest-car": "Nearest Car", "round-robin": "Round Robin"}


def write_positions_log(result: SimulationResult, path: Path) -> None:
    """One row per time step from 0: the floor of every elevator."""
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["time", *result.elevators])
        for time, floors in enumerate(result.positions):
            writer.writerow([time, *floors])


def write_events_log(result: SimulationResult, path: Path) -> None:
    """One row per event: assigned, boarded, left_behind, arrived."""
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["time", "passenger", "event", "elevator", "floor"])
        for e in result.events:
            writer.writerow([e.time, e.passenger, e.kind, e.elevator, e.floor])


def _median_text(value: float) -> str:
    """A median: a whole number without decimals, otherwise one decimal (it can fall between two values)."""
    return str(int(value)) if float(value).is_integer() else f"{value:.1f}"


def format_summary(result: SimulationResult) -> str:
    s = result.summary
    lines = (
        ["No passengers."]
        if s is None
        else [
            f"Passengers: {s.passengers}",
            f"Wait time:  min {s.wait_min}, max {s.wait_max}, average {s.wait_average:.2f}, "
            f"median {_median_text(s.wait_median)}, 95th percentile {s.wait_p95}, 99th percentile {s.wait_p99}",
            f"Total time: min {s.total_min}, max {s.total_max}, average {s.total_average:.2f}, "
            f"median {_median_text(s.total_median)}, 95th percentile {s.total_p95}, 99th percentile {s.total_p99}",
            f"Left behind: {s.left_behind} {'time' if s.left_behind == 1 else 'times'}",
            BEST_POSSIBLE.format(s.best_possible_average, "")
            + f"; this run: {s.total_average / s.best_possible_average:.2f}x",
            "Elevators:",
            *(f"  {e.name}: carried {e.carried}, idle {e.idle_share:.1%} of the time" for e in s.elevators),
            "Slowest passengers:",
            *(f"  {slow.passenger}: total {slow.total}" for slow in s.slowest),
        ]
    )
    if result.skipped:
        lines.append(f"Skipped rows: {len(result.skipped)} (numbered in input order, header not counted)")
        for skipped in result.skipped:
            values = ",".join("" if v is None else str(v) for v in skipped.values)
            lines.append(f"  row {skipped.row} ({values}): {skipped.reason}")
    return "\n".join(lines)


BEST_POSSIBLE = "Best possible average total: {:.2f} (each passenger with their own elevator{})"


def format_comparison(results: list[tuple[str, SimulationResult]], first_column: str = "scheduler") -> str:
    """One row per scheduler (or per building), all run on the same requests."""
    header = (first_column, "avg wait", "p95 wait", "avg total", "vs best", "p95 total", "max total", "left behind")
    rows = [header]
    for name, result in results:
        s = result.summary
        if s is None:
            rows.append((name, *["-"] * (len(header) - 1)))
            continue
        rows.append((
            name, f"{s.wait_average:.2f}", str(s.wait_p95), f"{s.total_average:.2f}",
            f"{s.total_average / s.best_possible_average:.2f}x", str(s.total_p95), str(s.total_max), str(s.left_behind),
        ))
    summaries = [result.summary for _, result in results if result.summary is not None]
    if not summaries:
        return _table(rows)
    return _table(rows) + "\n" + BEST_POSSIBLE.format(summaries[0].best_possible_average, "")


def format_seed_comparison(figures: list[AcrossRuns], tests: list[PairedTest]) -> str:
    """One row per scheduler, summarising several runs (one per seed) on the same building: the brief's summary
    statistics (D4) averaged over the runs, then the shortest wait and total in any run, the median wait and the
    times left behind, averaged over the runs, and a paired t-test line for each other scheduler (none for one run)."""
    header = ("scheduler", "avg wait", "avg in elevator", "avg total", "worst wait", "worst total", "vs best", "best in")
    rows = [header] + [
        (
            f.scheduler, f"{f.average_wait:.2f}", f"{f.average_in_elevator:.2f}", f"{f.average_total:.2f}",
            f"{f.worst_wait:.1f}", f"{f.worst_total:.1f}", f"{f.vs_best:.2f}x", f"{f.best_in} of {f.runs}",
        )
        for f in figures
    ]
    shortest = ", ".join(f"{f.scheduler} {f.shortest_wait} and {f.shortest_total}" for f in figures)
    medians_and_left_behind = ", ".join(f"{f.scheduler} {f.median_wait:.1f} and {f.left_behind:.1f}" for f in figures)
    runs = figures[0].runs
    return "\n".join([
        _table(rows),
        f"Shortest wait and total in any run: {shortest}",
        f"Median wait and times left behind, averaged over the runs: {medians_and_left_behind}",
        BEST_POSSIBLE.format(figures[0].best_possible_average, f"; average of the {runs} runs"),
        *(
            f"Paired t-test, {figures[0].scheduler} against {test.against}: average total {test.gap:.2f} shorter per run, "
            f"95% confidence interval {test.low:.2f} to {test.high:.2f}, t = {test.t:.2f} with {test.runs - 1} degrees of "
            f"freedom, p {'< 0.001' if test.p < 0.001 else f'= {test.p:.3f}'}"
            for test in tests
        ),
    ])


def format_weights(points: list[tuple[float, Figures]]) -> str:
    """One row per weight: Lowest Added Time's figures, each averaged over the runs (F1, F2)."""
    header = ("weight", "avg total", "p95 wait", "p99 wait", "worst wait")
    rows = [header] + [
        (f"{weight:g}", f"{f.average_total:.2f}", f"{f.wait_p95:.1f}", f"{f.wait_p99:.1f}", f"{f.worst_wait:.1f}")
        for weight, f in points
    ]
    return _table(rows)


def format_call_history(by_name: dict[str, list[tuple[float, Figures, int]]], runs: int) -> str:
    """A table per scheduler, one row per share of the next callers' delay: its figures, each averaged over the
    runs, and on how many runs its average total time is lower than without call history (F12)."""
    parts, header = [], ("next callers", "avg total", "p95 wait", "worst wait", "faster than 0")
    for name, points in by_name.items():
        rows = [header] + [
            (f"{value:g}", f"{f.average_total:.2f}", f"{f.wait_p95:.1f}", f"{f.worst_wait:.1f}", f"{faster}/{runs}")
            for value, f, faster in points
        ]
        parts += [f"{name}:", _table(rows)]
    return "\n".join(parts)


def format_elevators(lines: dict[str, Line]) -> str:
    """Three tables, rows by number of elevators, a column per scheduler (F5) or per building (F11): average total
    time, 95th percentile wait, worst wait."""
    names = list(lines)
    counts = [count for count, _ in lines[names[0]]]

    def table(cell) -> str:
        rows = [("elevators", *names)] + [
            (str(count), *(cell(lines[name][i][1]) for name in names)) for i, count in enumerate(counts)
        ]
        return _table(rows)

    return "\n".join([
        "Average total time:", table(lambda f: f"{f.average_total:.2f}"),
        "95th percentile wait:", table(lambda f: f"{f.wait_p95:.1f}"),
        "Worst wait:", table(lambda f: f"{f.worst_wait:.1f}"),
    ])


def format_load(lines: dict[str, Line], breaking: dict[str, float | None]) -> str:
    """A table per scheduler, rows by number of passengers: median, 95th and 99th percentile and worst wait (F6), with
    the breaking point marked (F7), then a line naming each scheduler's breaking point."""
    parts = []
    for name, line in lines.items():
        rows = [("passengers", "median wait", "p95 wait", "p99 wait", "worst wait")] + [
            (f"{load:g}", f"{f.wait_median:.1f}", f"{f.wait_p95:.1f}", f"{f.wait_p99:.1f}", f"{f.worst_wait:.1f}")
            for load, f in line
        ]
        marked = [
            row + ("  <- breaking point" if load == breaking[name] else "")
            for row, (load, _) in zip(_table(rows).splitlines()[1:], line)
        ]
        parts += [f"{name}:", _table(rows).splitlines()[0], *marked]
    lightest = next(iter(lines.values()))[0][0]
    points = ", ".join(f"{name} {'none' if load is None else f'{load:g}'}" for name, load in breaking.items())
    parts += [
        "",
        f"Breaking point (first load whose 95th percentile wait is more than twice its value at {lightest:g} passengers): "
        + points,
    ]
    return "\n".join(parts)


def traffic_text(experiment: str, traffic: Traffic, config: Config, loads: tuple[int, ...] = ()) -> str:
    """What an experiment ran on: `300 passengers over 1800 time steps, seeds 1-10 (3 elevators, 60 floors, capacity 10)`.
    The elevators and sky-lobby experiments name the elevators they try, the load experiment its range of passengers."""
    first, last = traffic.first_seed, traffic.first_seed + traffic.seeds - 1
    seeds = f"seed {first}" if first == last else f"seeds {first}-{last}"
    people = f"{loads[0]} to {loads[-1]}" if experiment == "load" else str(traffic.passengers)
    elevators = {
        "elevators": f"{ELEVATOR_COUNTS[0]}-{ELEVATOR_COUNTS[-1]}", "sky-lobby": " and ".join(map(str, SKY_LOBBY_COUNTS))
    }.get(experiment, str(config.elevators))
    return (
        f"{people} passengers over {traffic.duration} time steps, {seeds} "
        f"({elevators} elevators, {config.floors} floors, capacity {config.capacity})"
    )


def _table(rows: list[tuple[str, ...]]) -> str:
    """Columns separated by two spaces: the first left-aligned, the rest right-aligned."""
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    return "\n".join(
        "  ".join(cell.ljust(widths[0]) if i == 0 else cell.rjust(widths[i]) for i, cell in enumerate(row))
        for row in rows
    )
