"""Experiments over many runs: what one setting changes, on the same requests (assumptions F1-F3).

Works out the numbers only; reports.py formats the tables and charts.py draws the charts.
"""

from collections.abc import Iterable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace

from elevator.model import Summary
from elevator.schedulers import LowestAddedTime, scheduler_named
from elevator.simulation import Config, simulate
from elevator.traffic import generate

WEIGHTS = (0, 0.25, 0.5, 1, 2, 4, 8)  # the fairness weights tried (F2)


@dataclass(frozen=True)
class Traffic:
    """The generated requests each setting is run on: one traffic per seed, seeds 1 to `seeds`."""

    pattern: str
    passengers: int
    duration: int
    seeds: int


@dataclass(frozen=True)
class Figures:
    """One setting over the seeds' runs: each figure is the average of the runs' figures (F1)."""

    runs: int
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


def weights(traffics: Sequence[Traffic], config: Config) -> list[list[tuple[float, Figures]]]:
    """For each traffic, lowest added time at each weight in WEIGHTS, in that order (F2)."""
    settings = [[_Run(traffic, 0, config, "lowest-added-time", weight) for weight in WEIGHTS] for traffic in traffics]
    figures = _figures_for(settings)
    return [list(zip(WEIGHTS, row)) for row in figures]


def _figures_for(settings: list[list[_Run]]) -> list[list[Figures]]:
    """Runs every setting on each of its traffic's seeds, all at once, and averages each setting's runs."""
    runs = [
        replace(setting, seed=seed)
        for row in settings for setting in row for seed in range(1, setting.traffic.seeds + 1)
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
    scheduler = scheduler_named(run.scheduler) if run.weight is None else LowestAddedTime(weight=run.weight)
    return simulate(rows, run.config, scheduler).summary  # never None: generate makes at least 1 passenger


def _average(summaries: Iterable[Summary]) -> Figures:
    summaries = list(summaries)
    count = len(summaries)

    def mean(figure: str) -> float:
        return sum(getattr(s, figure) for s in summaries) / count

    return Figures(
        runs=count,
        average_total=mean("total_average"),
        wait_median=mean("wait_median"),
        wait_p95=mean("wait_p95"),
        wait_p99=mean("wait_p99"),
        worst_wait=mean("wait_max"),
    )
