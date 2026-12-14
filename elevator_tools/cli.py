"""Command line: `python -m elevator run requests.csv`, `compare`, `experiment`, `charts` (assumptions D1, D5, D7, F1, F2, F5-F7, F11, F12; display rule F9)."""

import argparse
import csv
from dataclasses import replace
from pathlib import Path

from elevator.inputs import COLUMNS
from elevator_tools.reports import (
    format_call_history, format_comparison, format_elevators, format_load, format_seed_comparison, format_summary,
    format_weights,
    traffic_text, write_events_log, write_positions_log,
)
from elevator.schedulers import SCHEDULERS, LowestAddedTime, scheduler_named
from elevator.simulation import Config, simulate
from elevator.traffic import PATTERNS, generate
from elevator_tools import experiments
from elevator_tools.animation import (
    RUN_LEGEND, SKY_LOBBY_NOTE, PageSet, compare_legend, sky_lobby_legend, write_animation_page,
)
from elevator_tools.comparison import across_runs, paired_tests
from elevator_tools.charts import write_charts

TRAFFIC_DEFAULTS = {"passengers": 300, "duration": 1800, "seed": 1}  # compare's generated traffic (D7)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m elevator", description=__doc__)
    building_options = argparse.ArgumentParser(add_help=False)
    building_options.add_argument("--elevators", type=int, default=Config.elevators)
    building_options.add_argument("--floors", type=int, default=Config.floors)
    building_options.add_argument("--capacity", type=int, default=Config.capacity)
    scheduler_options = argparse.ArgumentParser(add_help=False)
    scheduler_options.add_argument(
        "--weight", type=float,
        help="Lowest Added Time only: how much the delay to people already assigned counts (default 1; 0 = not at all)",
    )
    scheduler_options.add_argument(
        "--call-history", action="store_true",
        help="Lowest Added Time and Nearest Car: also count a tenth of the next callers' delay and move idle elevators "
        "toward recent callers (off by default)",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run", parents=[building_options, scheduler_options], help="simulate the requests in a CSV file (time,id,source,dest)")
    run.add_argument("requests", type=Path)
    run.add_argument("--scheduler", choices=SCHEDULERS, default="lowest-added-time", help="how calls are assigned")
    run.add_argument("--out-dir", type=Path, default=Path("output"), help="where the two logs and the animation page go")

    compare = commands.add_parser(
        "compare", parents=[building_options, scheduler_options],
        help="run every scheduler on the same requests: a CSV file, or generated traffic (all patterns by default)",
    )
    compare.add_argument("requests", type=Path, nargs="?", help="a CSV file; leave out to use generated traffic")
    compare.add_argument("--pattern", choices=PATTERNS, help="one traffic pattern (default: all three)")
    compare.add_argument(
        "--sky-lobby", type=int,
        help="instead of every scheduler: Lowest Added Time without and with a sky lobby at this floor (sky-lobby.html)",
    )
    compare.add_argument(
        "--schedulers", help="two or three of " + ", ".join(SCHEDULERS) + ", comma-separated, in the order shown (default: all)"
    )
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

    experiment = commands.add_parser(
        "experiment", help="run one setting at several values over many generated traffics and print the tables"
    )
    experiment.add_argument(
        "name", choices=EXPERIMENTS,
        help="weights: Lowest Added Time's fairness weight; elevators: 1 to 6 elevators; load: more and more passengers; "
        "sky-lobby: 3 and 6 elevators without and with a sky lobby; call-history: how much of the next callers' delay counts",
    )
    experiment.add_argument("--elevators", type=int, help=f"default {Config.elevators} (not with elevators)")
    experiment.add_argument("--floors", type=int, default=Config.floors)
    experiment.add_argument("--capacity", type=int, default=Config.capacity)
    experiment.add_argument("--pattern", choices=PATTERNS, help="one traffic pattern (default: all three)")
    experiment.add_argument("--seeds", type=int, default=10, help="traffics per setting, seeds 1 to N (default: %(default)s)")
    experiment.add_argument(
        "--passengers", type=int, help=f"people per traffic (default: {TRAFFIC_DEFAULTS['passengers']}); not with load"
    )
    experiment.add_argument(
        "--loads", type=_loads,
        help=f"load only: passengers to try, comma-separated (default: {','.join(map(str, experiments.LOADS))})",
    )
    experiment.add_argument("--sky-lobby", type=int, help="sky-lobby: its floor (default: half the floors, at least 3); call-history: a building with one there")
    experiment.add_argument(
        "--duration", type=int, default=TRAFFIC_DEFAULTS["duration"],
        help="time steps over which people call (default: %(default)s)",
    )

    charts = commands.add_parser("charts", help="write reproducible SVG charts for interview presentations")
    charts.add_argument("--seeds", type=int, default=10, help="traffics per pattern, seeds 1 to N (default: %(default)s)")
    charts.add_argument("--out-dir", type=Path, default=Path("docs/figures"), help="where the SVG charts go")

    args = parser.parse_args(argv)
    if args.command == "charts":
        _charts(args, parser)
        return
    if args.command == "experiment":
        _experiment_defaults(args, parser)
    try:
        config = Config(elevators=args.elevators, floors=args.floors, capacity=args.capacity)
    except ValueError as error:
        parser.error(str(error))
    _check_weight(args, parser)
    if getattr(args, "call_history", False) and getattr(args, "scheduler", None) == "round-robin":
        parser.error("--call-history applies to lowest-added-time and nearest-car only")
    if args.command == "run":
        _run(args, config, parser)
    elif args.command == "compare":
        _compare(args, config, parser)
    else:
        _experiment(args, config, parser)


def _charts(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    if args.seeds < 1:
        parser.error("--seeds must be at least 1")
    traffics = [experiments.Traffic(pattern, TRAFFIC_DEFAULTS["passengers"], TRAFFIC_DEFAULTS["duration"], args.seeds)
                for pattern in PATTERNS]
    for path in write_charts(args.out_dir, traffics, Config()):
        print(f"Chart: {path}")


def _run(args: argparse.Namespace, config: Config, parser: argparse.ArgumentParser) -> None:
    rows = _read_csv(args.requests, parser)
    result = simulate(rows, config, scheduler_named(args.scheduler, args.weight, args.call_history))
    args.out_dir.mkdir(parents=True, exist_ok=True)
    positions, events = args.out_dir / "positions.csv", args.out_dir / "events.csv"
    page = args.out_dir / "animation.html"
    write_positions_log(result, positions)
    write_events_log(result, events)
    title = f"Requests: {args.requests} ({_building_text(config)})"
    write_animation_page(page, [PageSet(title, [(_label(args.scheduler, args), result, config)])], RUN_LEGEND, config)
    print(f"Scheduler: {_label(args.scheduler, args)}")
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
            if args.sky_lobby is not None:
                parser.error("--sky-lobby writes a page for one traffic per pattern: leave out --seeds")
            if args.schedulers is not None:
                parser.error("--seeds compares all three schedulers: leave out --schedulers")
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
    if args.sky_lobby is None:  # one building per scheduler (E15: only those named)
        names = _schedulers(args, parser)
        columns = [(_label(name, args), config, name) for name in names]
        page, legend, first_column = args.out_dir / "compare.html", compare_legend(len(names)), "scheduler"
    else:  # Lowest Added Time in the building without and with a sky lobby (E13)
        if args.schedulers is not None:
            parser.error("--sky-lobby compares buildings under Lowest Added Time: leave out --schedulers")
        try:
            lobby = replace(config, sky_lobby=args.sky_lobby)
        except ValueError as error:
            parser.error(str(error))
        with_history = " (call history)" if args.call_history else ""
        columns = [(f"Every elevator stops at every floor{with_history}", config, "lowest-added-time"),
                   (f"Sky lobby at floor {args.sky_lobby}{with_history}", lobby, "lowest-added-time")]
        page, legend, first_column = args.out_dir / "sky-lobby.html", sky_lobby_legend(lobby), "building"
    page_sets = []
    for title, rows, label in runs:
        results = [(heading, simulate(rows, building, scheduler_named(name, args.weight, args.call_history)), building)
                   for heading, building, name in columns]
        page_sets.append(PageSet(title, results, label))
        print(title)
        print(format_comparison([(heading, result) for heading, result, _ in results], first_column))
        skipped = results[0][1].skipped
        if skipped:
            print(f"Skipped rows: {len(skipped)} (run it with `python -m elevator run` to see why)")
        print()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    # The page the site publishes (default traffic and building) links to the sky lobby page, on the same people.
    published = args.requests is None and all(v is None for v in traffic.values()) and config == Config()
    note = SKY_LOBBY_NOTE if published and args.sky_lobby is None and args.weight is None and not args.call_history else None
    write_animation_page(page, page_sets, legend, config, note)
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
        runs = [
            [(_label(name, args), simulate(rows, config, scheduler_named(name, args.weight, args.call_history))) for name in SCHEDULERS]
            for rows in traffics
        ]
        print(
            f"Traffic: {pattern}, {settings['passengers']} passengers over {settings['duration']} time steps, "
            f"seeds {seeds[0]}-{seeds[-1]} ({building_text})"
        )
        print(format_seed_comparison(across_runs(runs), paired_tests(runs)))
        print()


EXPERIMENTS = ("weights", "elevators", "load", "sky-lobby", "call-history")


def _loads(text: str) -> tuple[int, ...]:
    """--loads: passenger counts such as `100,200,300`."""
    try:
        loads = tuple(int(value) for value in text.split(","))
    except ValueError:
        loads = ()
    if not loads or loads[0] < 1 or any(b <= a for a, b in zip(loads, loads[1:])):
        raise argparse.ArgumentTypeError("--loads must be whole numbers of passengers, 1 or more, in rising order")
    return loads


def _experiment_defaults(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    """Refuses the option for the setting an experiment varies itself, and fills in the other defaults (F5, F6)."""
    if args.name == "elevators" and args.elevators is not None:
        parser.error("experiment elevators tries 1 to 6 elevators: leave out --elevators")
    if args.name == "load" and args.passengers is not None:
        parser.error("experiment load sets the passengers with --loads: leave out --passengers")
    if args.name != "load" and args.loads is not None:
        parser.error("--loads is for experiment load only")
    if args.name == "sky-lobby" and args.elevators is not None:
        parser.error("experiment sky-lobby tries 3 and 6 elevators: leave out --elevators")
    if args.name not in ("sky-lobby", "call-history") and args.sky_lobby is not None:
        parser.error("--sky-lobby is for experiments sky-lobby and call-history only")
    if args.name == "sky-lobby" and args.sky_lobby is None:
        args.sky_lobby = max(3, args.floors // 2)  # low elevators need two floors below it (F11, G1)
    if args.elevators is None:
        args.elevators = Config.elevators
    if args.passengers is None:
        args.passengers = TRAFFIC_DEFAULTS["passengers"]
    if args.loads is None:
        args.loads = experiments.LOADS


def _experiment(args: argparse.Namespace, config: Config, parser: argparse.ArgumentParser) -> None:
    if args.seeds < 1:
        parser.error("--seeds must be at least 1")
    patterns = [args.pattern] if args.pattern else list(PATTERNS)
    traffics = [experiments.Traffic(pattern, args.passengers, args.duration, args.seeds) for pattern in patterns]
    passengers = args.loads if args.name == "load" else (args.passengers,)
    try:
        for traffic in traffics:  # refuse impossible settings before anything runs
            generate(traffic.pattern, passengers[0], config.floors, traffic.duration, seed=1)
    except ValueError as error:
        parser.error(str(error))
    if args.name == "weights":
        results = experiments.weights(traffics, config)
        print("Lowest Added Time at each fairness weight (0: only the new passenger's own time counts; 1: the default).")
        tables = [format_weights(points) for points in results]
    elif args.name == "elevators":
        results = experiments.elevators(traffics, config)
        print("Every scheduler with 1 to 6 elevators.")
        tables = [format_elevators(lines) for lines in results]
    elif args.name == "sky-lobby":
        try:
            Config(elevators=max(experiments.SKY_LOBBY_COUNTS), floors=config.floors, sky_lobby=args.sky_lobby)
        except ValueError as error:
            parser.error(str(error))
        results = experiments.sky_lobby(traffics, config, args.sky_lobby)
        print(f"Lowest Added Time without and with a sky lobby at floor {args.sky_lobby} "
              "(express, low and high elevators in thirds).")
        tables = [format_elevators(lines) for lines in results]
    elif args.name == "load":
        results = experiments.load(traffics, args.loads, config)
        breaking = [experiments.breaking_points(lines) for lines in results]
        print(f"Every scheduler with {', '.join(map(str, args.loads))} passengers over the same period.")
        tables = [format_load(lines, points) for lines, points in zip(results, breaking)]
    else:
        try:
            config = replace(config, sky_lobby=args.sky_lobby)  # None: no sky lobby (F12)
        except ValueError as error:
            parser.error(str(error))
        checks = [replace(t, first_seed=experiments.CHECK_SEEDS_FROM) for t in traffics]
        traffics = [t for pair in zip(traffics, checks) for t in pair]  # each pattern: picking seeds, then check seeds
        patterns = [t.pattern for t in traffics]
        results = experiments.call_history(traffics, config)
        building = f", with a sky lobby at floor {args.sky_lobby}" if args.sky_lobby else ""
        print(f"Lowest Added Time and Nearest Car with each share of the next callers' delay counted{building} "
              "(0: call history off, the default; 0.1: call history on; 1: counted in full).")
        print(f"The share was picked on seeds 1-10; seeds from {experiments.CHECK_SEEDS_FROM} were kept for checking it.")
        tables = [format_call_history(by_name, args.seeds) for by_name in results]
    print("Each figure is the average over the runs.\n")
    for pattern, traffic, table in zip(patterns, traffics, tables):
        print(f"Traffic: {pattern}, {traffic_text(args.name, traffic, config, args.loads)}")
        print(table)
        print()


def _check_weight(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    """--weight is a number 0 or more, for Lowest Added Time only (C5)."""
    if getattr(args, "weight", None) is None:
        return
    if getattr(args, "scheduler", "lowest-added-time") != "lowest-added-time":
        parser.error("--weight applies to lowest-added-time only")
    try:
        LowestAddedTime(weight=args.weight)
    except ValueError as error:
        parser.error(f"--weight: {error}")


def _schedulers(args: argparse.Namespace, parser: argparse.ArgumentParser) -> list[str]:
    """The schedulers `compare` shows: those named with --schedulers, in that order, or all three."""
    if args.schedulers is None:
        return list(SCHEDULERS)
    names = args.schedulers.split(",")
    if any(name not in SCHEDULERS for name in names) or len(set(names)) != len(names) or len(names) < 2:
        parser.error(f"--schedulers takes two or three of {', '.join(SCHEDULERS)}, each once")
    return names


def _label(name: str, args: argparse.Namespace) -> str:
    """The scheduler's name, with the settings given: `lowest-added-time (weight 0.5, call history)`."""
    settings = [f"weight {args.weight:g}"] if name == "lowest-added-time" and args.weight is not None else []
    if name != "round-robin" and args.call_history:
        settings.append("call history")
    return f"{name} ({', '.join(settings)})" if settings else name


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
