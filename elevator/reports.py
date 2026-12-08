"""Formatting only: the summary text and the two log files (assumption D3)."""

import csv
from pathlib import Path

from elevator.charts import Chart, Panel, Point, Series
from elevator.comparison import AcrossRuns
from elevator.experiments import Figures, Traffic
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


def traffic_text(traffic: Traffic, config: Config) -> str:
    """What an experiment ran on: `300 passengers over 1800 time steps, seeds 1-10 (3 elevators, 60 floors, capacity 10)`."""
    seeds = "seed 1" if traffic.seeds == 1 else f"seeds 1-{traffic.seeds}"
    return (
        f"{traffic.passengers} passengers over {traffic.duration} time steps, {seeds} "
        f"({config.elevators} elevators, {config.floors} floors, capacity {config.capacity})"
    )


def weights_chart(patterns: list[str], results: list[list[tuple[float, Figures]]], traffic: str) -> Chart:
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


def _table(rows: list[tuple[str, ...]]) -> str:
    """Columns separated by two spaces: the first left-aligned, the rest right-aligned."""
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    return "\n".join(
        "  ".join(cell.ljust(widths[0]) if i == 0 else cell.rjust(widths[i]) for i, cell in enumerate(row))
        for row in rows
    )
