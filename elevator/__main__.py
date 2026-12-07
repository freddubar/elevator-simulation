"""Command line: `python -m elevator run requests.csv`, `python -m elevator compare` (assumptions D1, D5, D7)."""

import argparse
import csv
from pathlib import Path

from elevator.inputs import COLUMNS
from elevator.reports import format_comparison, format_summary, write_events_log, write_positions_log
from elevator.schedulers import SCHEDULERS, scheduler_named
from elevator.simulation import Config, simulate
from elevator.traffic import PATTERNS, generate


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m elevator", description=__doc__)
    building = argparse.ArgumentParser(add_help=False)
    building.add_argument("--elevators", type=int, default=Config.elevators)
    building.add_argument("--floors", type=int, default=Config.floors)
    building.add_argument("--capacity", type=int, default=Config.capacity)
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run", parents=[building], help="simulate the requests in a CSV file (time,id,source,dest)")
    run.add_argument("requests", type=Path)
    run.add_argument("--scheduler", choices=SCHEDULERS, default="lowest-added-time", help="how calls are assigned")
    run.add_argument("--out-dir", type=Path, default=Path("output"), help="where the two logs go")

    compare = commands.add_parser(
        "compare", parents=[building],
        help="run every scheduler on the same requests: a CSV file, or generated traffic (all patterns by default)",
    )
    compare.add_argument("requests", type=Path, nargs="?", help="a CSV file; leave out to use generated traffic")
    compare.add_argument("--pattern", choices=PATTERNS, help="one traffic pattern (default: all three)")
    compare.add_argument("--passengers", type=int, default=300)
    compare.add_argument("--duration", type=int, default=1800, help="time steps over which people call")
    compare.add_argument("--seed", type=int, default=1)

    args = parser.parse_args(argv)
    try:
        config = Config(elevators=args.elevators, floors=args.floors, capacity=args.capacity)
    except ValueError as error:
        parser.error(str(error))
    if args.command == "run":
        _run(args, config, parser)
    else:
        _compare(args, config, parser)


def _run(args: argparse.Namespace, config: Config, parser: argparse.ArgumentParser) -> None:
    rows = _read_csv(args.requests, parser)
    result = simulate(rows, config, scheduler_named(args.scheduler))
    args.out_dir.mkdir(parents=True, exist_ok=True)
    positions, events = args.out_dir / "positions.csv", args.out_dir / "events.csv"
    write_positions_log(result, positions)
    write_events_log(result, events)
    print(f"Scheduler: {args.scheduler}")
    print(format_summary(result))
    print(f"Positions log: {positions}")
    print(f"Events log:    {events}")


def _compare(args: argparse.Namespace, config: Config, parser: argparse.ArgumentParser) -> None:
    building = f"{config.elevators} elevators, {config.floors} floors, capacity {config.capacity}"
    if args.requests is not None:
        inputs = [(f"Requests: {args.requests} ({building})", _read_csv(args.requests, parser))]
    else:
        if args.passengers < 1 or args.duration < 1:
            parser.error("--passengers and --duration must be at least 1")
        inputs = [
            (
                f"Traffic: {pattern}, {args.passengers} passengers over {args.duration} time steps, "
                f"seed {args.seed} ({building})",
                generate(pattern, args.passengers, config.floors, args.duration, args.seed),
            )
            for pattern in ([args.pattern] if args.pattern else PATTERNS)
        ]
    for title, rows in inputs:
        results = [(name, simulate(rows, config, scheduler_named(name))) for name in SCHEDULERS]
        print(title)
        print(format_comparison(results))
        print()


def _read_csv(path: Path, parser: argparse.ArgumentParser) -> list[list[str]]:
    """The rows after the header. A spreadsheet's byte-order mark and spaces in the header are allowed."""
    try:
        with path.open(newline="", encoding="utf-8-sig") as f:
            lines = list(csv.reader(f))
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        parser.error(f"cannot read {path}: {error}")
    header = [name.strip() for name in lines[0]] if lines else []
    if header != list(COLUMNS):
        parser.error(f"the first line must be the header {','.join(COLUMNS)} (found: {','.join(header)})")
    return lines[1:]


if __name__ == "__main__":
    main()
