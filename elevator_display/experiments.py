"""Experiments over many runs: what one setting changes, on the same requests (assumptions F1, F2, F5-F7, F11, F12).

Works out the numbers only; reports.py formats the tables.
"""

from collections.abc import Iterable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace

from elevator.model import Summary
from elevator.schedulers import SCHEDULERS, LowestAddedTime, NearestCar, scheduler_named
from elevator.simulation import Config, simulate
from elevator.traffic import generate

WEIGHTS = (0, 0.25, 0.5, 1, 2, 4, 8)  # the fairness weights tried (F2)
ELEVATOR_COUNTS = (1, 2, 3, 4, 5, 6)  # the buildings tried by the elevators experiment (F5)
LOADS = (100, 200, 300, 400, 500, 600)  # passengers tried by the load experiment by default (F6)
SKY_LOBBY_COUNTS = (3, 6)  # the buildings tried without and with a sky lobby (F11)
NEXT_CALLERS_SHARES = (0, 0.05, 0.1, 0.15, 1)  # how much of the next callers' delay counts, at each value tried (F12)
CALL_HISTORY_SCHEDULERS = ("lowest-added-time", "nearest-car")  # the schedulers that can use call history (C10)
CHECK_SEEDS_FROM = 21  # the call-history experiment's check traffics: seeds never used to pick its share (F12)


@dataclass(frozen=True)
class Traffic:
    """The generated requests each setting is run on: one traffic per seed, `seeds` of them from `first_seed`."""

    pattern: str
    passengers: int
    duration: int
    seeds: int
    first_seed: int = 1

    @property
    def seed_range(self) -> range:
        return range(self.first_seed, self.first_seed + self.seeds)


@dataclass(frozen=True)
class Figures:
    """One setting over the seeds' runs: each figure is the average of the runs' figures (F1)."""

    average_total: float
    wait_median: float
    wait_p95: float
    wait_p99: float
    worst_wait: float


@dataclass(frozen=True)
class _Run:
    """One simulation: a seed's requests in a building, under one scheduler."""

    traffic: Traffic
    seed: int
    config: Config
    scheduler: str
    weight: float | None = None  # lowest added time's weight; None for the scheduler's default
    next_callers_share: float | None = None  # the share of the next callers' delay counted; None: the scheduler's default


# One scheduler's figures at each value of the setting tried: [(value, figures), ...] in the order tried.
Line = list[tuple[float, Figures]]


def weights(traffics: Sequence[Traffic], config: Config) -> list[Line]:
    """For each traffic, lowest added time at each weight in WEIGHTS (F2)."""
    settings = [[_Run(traffic, 0, config, "lowest-added-time", weight) for weight in WEIGHTS] for traffic in traffics]
    return [list(zip(WEIGHTS, row)) for row in _figures_for(settings)]


def elevators(traffics: Sequence[Traffic], config: Config) -> list[dict[str, Line]]:
    """For each traffic and scheduler, its figures with each number of elevators in ELEVATOR_COUNTS (F5).

    `config` gives the floors and capacity; its number of elevators is not used.
    """
    settings = [
        [_Run(traffic, 0, replace(config, elevators=count), name) for name in SCHEDULERS for count in ELEVATOR_COUNTS]
        for traffic in traffics
    ]
    return [_by_column(SCHEDULERS, ELEVATOR_COUNTS, row) for row in _figures_for(settings)]


def load(traffics: Sequence[Traffic], loads: Sequence[int], config: Config) -> list[dict[str, Line]]:
    """For each traffic and scheduler, its figures with each number of passengers in `loads` (F6).

    Each traffic gives the pattern, the period and the seeds; its number of passengers is not used.
    """
    settings = [
        [_Run(replace(traffic, passengers=passengers), 0, config, name) for name in SCHEDULERS for passengers in loads]
        for traffic in traffics
    ]
    return [_by_column(SCHEDULERS, loads, row) for row in _figures_for(settings)]


def sky_lobby(traffics: Sequence[Traffic], config: Config, floor: int) -> list[dict[str, Line]]:
    """For each traffic, lowest added time with each number of elevators in SKY_LOBBY_COUNTS, without and with
    a sky lobby at `floor` (F11), as {"without": line, "with sky lobby": line}.

    `config` gives the floors and capacity; its number of elevators is not used.
    """
    buildings = {"without": None, "with sky lobby": floor}
    settings = [
        [_Run(traffic, 0, replace(config, elevators=count, sky_lobby=lobby), "lowest-added-time")
         for lobby in buildings.values() for count in SKY_LOBBY_COUNTS]
        for traffic in traffics
    ]
    return [_by_column(buildings, SKY_LOBBY_COUNTS, row) for row in _figures_for(settings)]


def call_history(traffics: Sequence[Traffic], config: Config) -> list[dict[str, list[tuple[float, Figures, int]]]]:
    """For each traffic, each scheduler that can use call history at each value in NEXT_CALLERS_SHARES (F12): its
    figures, and on how many of the traffic's seeds its average total time is lower than without it (0)."""
    results = []
    for traffic in traffics:
        seeds = traffic.seed_range
        runs = [_Run(traffic, seed, config, name, next_callers_share=value)
                for name in CALL_HISTORY_SCHEDULERS for value in NEXT_CALLERS_SHARES for seed in seeds]
        summaries = iter(_summaries(runs))
        by_name = {}
        for name in CALL_HISTORY_SCHEDULERS:
            by_value = [[next(summaries) for _ in seeds] for _ in NEXT_CALLERS_SHARES]
            by_name[name] = [
                (value, _average(runs), sum(s.total_average < s0.total_average for s, s0 in zip(runs, by_value[0])))
                for value, runs in zip(NEXT_CALLERS_SHARES, by_value)
            ]
        results.append(by_name)
    return results


def breaking_point(line: Sequence[tuple[float, float]]) -> float | None:
    """The first load whose 95th percentile wait is more than twice its value at the lightest (first) load;
    None if there is none (F7). `line` holds (load, 95th percentile wait) in rising order of load."""
    lightest = line[0][1]
    return next((load for load, p95 in line if p95 > 2 * lightest), None)


def breaking_points(lines: dict[str, Line]) -> dict[str, float | None]:
    """Each scheduler's breaking point from its figures over the loads (F7)."""
    return {name: breaking_point([(load, f.wait_p95) for load, f in line]) for name, line in lines.items()}


def _by_column(names: Iterable[str], values: Sequence[float], figures: list[Figures]) -> dict[str, Line]:
    """Figures listed column by column (a scheduler or a building), each over `values`, as {name: [(value, figures), ...]}."""
    count = len(values)
    return {name: list(zip(values, figures[i * count:(i + 1) * count])) for i, name in enumerate(names)}


def _figures_for(settings: list[list[_Run]]) -> list[list[Figures]]:
    """Runs every setting on each of its traffic's seeds, all at once, and averages each setting's runs."""
    runs = [
        replace(setting, seed=seed)
        for row in settings for setting in row for seed in setting.traffic.seed_range
    ]
    summaries = iter(_summaries(runs))
    return [[_average([next(summaries) for _ in range(s.traffic.seeds)]) for s in row] for row in settings]


def _summaries(runs: list[_Run]) -> list[Summary]:
    """Each run's summary, in the order given. The runs are independent, so they share the computer's cores."""
    with ProcessPoolExecutor() as pool:
        return list(pool.map(_summary, runs))


def _summary(run: _Run) -> Summary:
    t = run.traffic
    rows = generate(t.pattern, t.passengers, run.config.floors, t.duration, run.seed)
    if run.next_callers_share is None:
        scheduler = scheduler_named(run.scheduler, run.weight)
    else:
        kind = {"lowest-added-time": LowestAddedTime, "nearest-car": NearestCar}[run.scheduler]
        scheduler = kind(next_callers_share=run.next_callers_share)
    return simulate(rows, run.config, scheduler).summary  # never None: generate makes at least 1 passenger


def _average(summaries: Iterable[Summary]) -> Figures:
    summaries = list(summaries)
    count = len(summaries)

    def mean(figure: str) -> float:
        return sum(getattr(s, figure) for s in summaries) / count

    return Figures(
        average_total=mean("total_average"),
        wait_median=mean("wait_median"),
        wait_p95=mean("wait_p95"),
        wait_p99=mean("wait_p99"),
        worst_wait=mean("wait_max"),
    )
