"""Command line: `python -m elevator run requests.csv` (assumptions D1, D5)."""

import argparse
import csv
from pathlib import Path

from elevator.reports import format_summary, write_events_log, write_positions_log
from elevator.schedulers import RoundRobin
from elevator.simulation import Config, simulate


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m elevator", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="simulate the requests in a CSV file (time,id,source,dest)")
    run.add_argument("requests", type=Path)
    run.add_argument("--elevators", type=int, default=Config.elevators)
    run.add_argument("--floors", type=int, default=Config.floors)
    run.add_argument("--capacity", type=int, default=Config.capacity)
    run.add_argument("--out-dir", type=Path, default=Path("output"), help="where the two logs go")
    args = parser.parse_args(argv)

    try:
        config = Config(elevators=args.elevators, floors=args.floors, capacity=args.capacity)
    except ValueError as error:
        parser.error(str(error))
    with args.requests.open(newline="") as f:
        rows = list(csv.DictReader(f))
    result = simulate(rows, config, RoundRobin())

    args.out_dir.mkdir(parents=True, exist_ok=True)
    positions, events = args.out_dir / "positions.csv", args.out_dir / "events.csv"
    write_positions_log(result, positions)
    write_events_log(result, events)
    print(format_summary(result))
    print(f"Positions log: {positions}")
    print(f"Events log:    {events}")


if __name__ == "__main__":
    main()
