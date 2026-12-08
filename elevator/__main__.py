"""Command line: `python -m elevator run requests.csv`, `python -m elevator compare` (assumptions D1, D5, D7)."""

import argparse
import csv
from pathlib import Path

from elevator.animation import COMPARE_LEGEND, RUN_LEGEND, PageSet, write_animation_page
from elevator.comparison import across_runs
from elevator.inputs import COLUMNS
from elevator.reports import format_comparison, format_seed_comparison, format_summary, write_events_log, write_positions_log
from elevator.schedulers import SCHEDULERS, scheduler_named
from elevator.simulation import Config, simulate
from elevator.traffic import PATTERNS, generate

TRAFFIC_DEFAULTS = {"passengers": 300, "duration": 1800, "seed": 1}  # compare's generated traffic (D7)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m elevator", description=__doc__)
    building_options = argparse.ArgumentParser(add_help=False)
    building_options.add_argument("--elevators", type=int, default=Config.elevators)
    building_options.add_argument("--floors", type=int, default=Config.floors)
    building_options.add_argument("--capacity", type=int, default=Config.capacity)
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run", parents=[building_options], help="simulate the requests in a CSV file (time,id,source,dest)")
    run.add_argument("requests", type=Path)
    run.add_argument("--scheduler", choices=SCHEDULERS, default="lowest-added-time", help="how calls are assigned")
    run.add_argument("--out-dir", type=Path, default=Path("output"), help="where the two logs and the animation page go")

    compare = commands.add_parser(
        "compare", parents=[building_options],
        help="run every scheduler on the same requests: a CSV file, or generated traffic (all patterns by default)",
    )
    compare.add_argument("requests", type=Path, nargs="?", help="a CSV file; leave out to use generated traffic")
    compare.add_argument("--pattern", choices=PATTERNS, help="one traffic pattern (default: all three)")
    compare.add_argument("--passengers", type=int, help=f"default {TRAFFIC_DEFAULTS['passengers']}")
    compare.add_argument(
        "--duration", type=int, help=f"time steps over which people call (default {TRAFFIC_DEFAULTS['duration']})"
    )
    compare.add_argument("--seed", type=int, help=f"default {TRAFFIC_DEFAULTS['seed']}")
    compare.add_argument(
        "--out-dir", type=Path, default=Path("output"), help="where the animation page goes (not written with --seeds)"
    )
    compare.add_argument(
        "--seeds", type=int, help="run this many random traffics (seeds --seed, --seed+1, ...) and summarise them"
    )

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
    page = args.out_dir / "animation.html"
    write_positions_log(result, positions)
    write_events_log(result, events)
    title = f"Requests: {args.requests} ({_building_text(config)})"
    write_animation_page(page, [PageSet(title, [(args.scheduler, result)])], RUN_LEGEND, config)
    print(f"Scheduler: {args.scheduler}")
    print(format_summary(result))
    print(f"Positions log: {positions}")
    print(f"Events log:    {events}")
    print(f"Animation:     {page}")


def _building_text(config: Config) -> str:
    return f"{config.elevators} elevators, {config.floors} floors, capacity {config.capacity}"


def _compare(args: argparse.Namespace, config: Config, parser: argparse.ArgumentParser) -> None:
    building_text = _building_text(config)
    traffic = {name: getattr(args, name) for name in ("pattern", "seeds", *TRAFFIC_DEFAULTS)}
    if args.requests is not None:
        if any(value is not None for value in traffic.values()):
            parser.error(
                "use a CSV file or the traffic options (--pattern, --passengers, --duration, --seed, --seeds), not both"
            )
        runs = [(f"Requests: {args.requests} ({building_text})", _read_csv(args.requests, parser), None)]
    else:
        settings = {name: traffic[name] if traffic[name] is not None else default for name, default in TRAFFIC_DEFAULTS.items()}
        if args.seeds is not None:
            _compare_seeds(args, config, parser, settings, building_text)
            return
        try:
            runs = [
                (
                    f"Traffic: {pattern}, {settings['passengers']} passengers over {settings['duration']} time steps, "
                    f"seed {settings['seed']} ({building_text})",
                    generate(pattern, floors=config.floors, **settings),
                    pattern.capitalize(),  # its button on the animation page's switch
                )
                for pattern in ([args.pattern] if args.pattern else PATTERNS)
            ]
        except ValueError as error:
            parser.error(str(error))
    page_sets = []
    for title, rows, label in runs:
        results = [(name, simulate(rows, config, scheduler_named(name))) for name in SCHEDULERS]
        page_sets.append(PageSet(title, results, label))
        print(title)
        print(format_comparison(results))
        skipped = results[0][1].skipped
        if skipped:
            print(f"Skipped rows: {len(skipped)} (run it with `python -m elevator run` to see why)")
        print()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    page = args.out_dir / "compare.html"
    write_animation_page(page, page_sets, COMPARE_LEGEND, config)
    print(f"Animation:     {page}")


def _compare_seeds(
    args: argparse.Namespace, config: Config, parser: argparse.ArgumentParser, settings: dict[str, int], building_text: str
) -> None:
    if args.seeds < 1:
        parser.error("--seeds must be at least 1")
    seeds = range(settings["seed"], settings["seed"] + args.seeds)
    for pattern in [args.pattern] if args.pattern else PATTERNS:
        try:
            traffics = [
                generate(pattern, settings["passengers"], config.floors, settings["duration"], seed) for seed in seeds
            ]
        except ValueError as error:
            parser.error(str(error))
        runs = [[(name, simulate(rows, config, scheduler_named(name))) for name in SCHEDULERS] for rows in traffics]
        print(
            f"Traffic: {pattern}, {settings['passengers']} passengers over {settings['duration']} time steps, "
            f"seeds {seeds[0]}-{seeds[-1]} ({building_text})"
        )
        print(format_seed_comparison(across_runs(runs)))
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
