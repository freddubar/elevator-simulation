"""Formatting only: the summary text and the two log files (assumption D3)."""

import csv
from pathlib import Path

from elevator.charts import Chart, Panel, Point, Series
from elevator.comparison import AcrossRuns
from elevator.experiments import ELEVATOR_COUNTS, Figures, Line, Traffic
from elevator.simulation import Config, SimulationResult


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


def format_comparison(results: list[tuple[str, SimulationResult]]) -> str:
    """One row per scheduler, all run on the same requests."""
    header = ("scheduler", "avg wait", "p95 wait", "avg total", "vs best", "p95 total", "max total", "left behind")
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


def format_seed_comparison(figures: list[AcrossRuns]) -> str:
    """One row per scheduler, summarising several runs (one per seed) on the same building."""
    header = ("scheduler", "avg total", "lowest run", "highest run", "vs best", "avg p95 total", "best in")
    rows = [header] + [
        (
            f.scheduler, f"{f.average_total:.2f}", f"{f.lowest_run:.2f}", f"{f.highest_run:.2f}", f"{f.vs_best:.2f}x",
            f"{f.average_p95_total:.1f}", f"{f.best_in} of {f.runs}",
        )
        for f in figures
    ]
    runs = figures[0].runs
    return _table(rows) + "\n" + BEST_POSSIBLE.format(figures[0].best_possible_average, f"; average of the {runs} runs")


def format_weights(points: list[tuple[float, Figures]]) -> str:
    """One row per weight: lowest added time's figures, each averaged over the runs (F1, F2)."""
    header = ("weight", "avg total", "p95 wait", "p99 wait", "worst wait")
    rows = [header] + [
        (f"{weight:g}", f"{f.average_total:.2f}", f"{f.wait_p95:.1f}", f"{f.wait_p99:.1f}", f"{f.worst_wait:.1f}")
        for weight, f in points
    ]
    return _table(rows)


def format_elevators(lines: dict[str, Line]) -> str:
    """Two tables, rows by number of elevators, a column per scheduler: average total time, 95th percentile wait (F5)."""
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
    ])


def format_load(lines: dict[str, Line], breaking: dict[str, float | None]) -> str:
    """A table per scheduler, rows by number of passengers: median, 95th and 99th percentile wait (F6), with
    the breaking point marked (F7), then a line naming each scheduler's breaking point."""
    parts = []
    for name, line in lines.items():
        rows = [("passengers", "median wait", "p95 wait", "p99 wait")] + [
            (f"{load:g}", f"{f.wait_median:.1f}", f"{f.wait_p95:.1f}", f"{f.wait_p99:.1f}") for load, f in line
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
    The elevators experiment names its range of elevators, the load experiment its range of passengers."""
    seeds = "seed 1" if traffic.seeds == 1 else f"seeds 1-{traffic.seeds}"
    people = f"{loads[0]} to {loads[-1]}" if experiment == "load" else str(traffic.passengers)
    elevators = (
        f"{ELEVATOR_COUNTS[0]}-{ELEVATOR_COUNTS[-1]}" if experiment == "elevators" else str(config.elevators)
    )
    return (
        f"{people} passengers over {traffic.duration} time steps, {seeds} "
        f"({elevators} elevators, {config.floors} floors, capacity {config.capacity})"
    )


def weights_chart(patterns: list[str], results: list[Line], traffic: str) -> Chart:
    """Average total time across, worst wait up; one point per weight, labelled, one line per pattern (F3)."""
    series = tuple(
        Series(pattern, tuple(Point(f.average_total, f.worst_wait, f"{weight:g}") for weight, f in points))
        for pattern, points in zip(patterns, results)
    )
    panel = Panel("Lowest added time, one point per weight", "Average total time (time steps)", "Worst wait (time steps)", series)
    return Chart(
        "Fairness weight: average total time against worst wait", (panel,),
        f"Each point: lowest added time at one weight (labelled); average over the runs.\n{traffic}",
    )


def elevators_chart(patterns: list[str], results: list[dict[str, Line]], traffic: str) -> Chart:
    """A panel per pattern: average total time against the number of elevators, one line per scheduler. The y axis
    starts at 0 and covers the values from 2 elevators up; higher ones (1 elevator, overloaded) sit on its top
    edge (F5, F8)."""
    panels = []
    for pattern, lines in zip(patterns, results):
        series = tuple(
            Series(name, tuple(Point(count, f.average_total) for count, f in line)) for name, line in lines.items()
        )
        y_max = max(f.average_total for line in lines.values() for count, f in line if count >= 2)
        panels.append(Panel(pattern, "Elevators", "Average total time (time steps)", series, y_from_zero=True, y_max=y_max))
    return Chart(
        "Elevators needed: average total time by number of elevators", tuple(panels), f"Average over the runs. {traffic}"
    )


def load_chart(
    patterns: list[str], results: list[dict[str, Line]], breaking: list[dict[str, float | None]], traffic: str
) -> Chart:
    """A row per pattern, a panel per wait figure: passengers across, wait up from 0, one line per scheduler; each
    scheduler's breaking point ringed and labelled on the 95th percentile panel (F6, F7)."""
    figures = (("median wait", "wait_median"), ("95th percentile wait", "wait_p95"), ("99th percentile wait", "wait_p99"))
    panels = []
    for pattern, lines, points in zip(patterns, results, breaking):
        for title, figure in figures:
            series = tuple(
                Series(name, tuple(
                    Point(load, getattr(f, figure), *(("breaking point", True) if figure == "wait_p95" and load == points[name] else ()))
                    for load, f in line
                ))
                for name, line in lines.items()
            )
            panels.append(Panel(f"{pattern}: {title}", "Passengers", "Wait (time steps)", series, y_from_zero=True))
    return Chart(
        "Breaking point: waits as the number of passengers grows", tuple(panels), f"Average over the runs. {traffic}", 3
    )


def _table(rows: list[tuple[str, ...]]) -> str:
    """Columns separated by two spaces: the first left-aligned, the rest right-aligned."""
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    return "\n".join(
        "  ".join(cell.ljust(widths[0]) if i == 0 else cell.rjust(widths[i]) for i, cell in enumerate(row))
        for row in rows
    )
