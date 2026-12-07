"""Formatting only: the summary text and the two log files (assumption D3)."""

import csv
from pathlib import Path

from elevator.simulation import SimulationResult


def write_positions_log(result: SimulationResult, path: Path) -> None:
    """One row per time step from 0: the floor of every elevator."""
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["time", *(f"E{i + 1}" for i in range(len(result.positions[0])))])
        for time, floors in enumerate(result.positions):
            writer.writerow([time, *floors])


def write_events_log(result: SimulationResult, path: Path) -> None:
    """One row per event: assigned, boarded, arrived."""
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["time", "passenger", "event", "elevator", "floor"])
        for e in result.events:
            writer.writerow([e.time, e.passenger, e.kind, e.elevator, e.floor])


def format_summary(result: SimulationResult) -> str:
    s = result.summary
    if s is None:
        return "No passengers."
    return "\n".join(
        [
            f"Passengers: {s.passengers}",
            f"Wait time:  min {s.wait_min}, max {s.wait_max}, average {s.wait_average:.2f}",
            f"Total time: min {s.total_min}, max {s.total_max}, average {s.total_average:.2f}",
        ]
    )
