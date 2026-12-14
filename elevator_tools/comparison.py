"""Figures across several runs of the same building, one run per seed (assumption D7)."""

import math
import statistics
from dataclasses import dataclass

from elevator.simulation import SimulationResult


@dataclass(frozen=True)
class AcrossRuns:
    """One scheduler over several runs."""

    scheduler: str
    runs: int
    average_wait: float  # the average of the runs' average waits
    average_total: float  # the average of the runs' average total times
    worst_wait: float  # each run's longest wait, averaged over the runs
    worst_total: float  # each run's longest total time, averaged over the runs
    shortest_wait: int  # the shortest wait in any run
    shortest_total: int  # the shortest total time in any run
    median_wait: float  # the runs' median waits, averaged
    left_behind: float  # times someone was left behind per run, averaged
    best_possible_average: float  # averaged over the runs; the same for every scheduler
    best_in: int  # runs where this scheduler had the lowest average total (ties count for each)

    @property
    def average_in_elevator(self) -> float:
        return self.average_total - self.average_wait

    @property
    def vs_best(self) -> float:
        return self.average_total / self.best_possible_average


def across_runs(runs: list[list[tuple[str, SimulationResult]]]) -> list[AcrossRuns]:
    """`runs` holds, for each seed, every scheduler's result on that seed's requests."""
    count = len(runs)
    best_possible = sum(run[0][1].summary.best_possible_average for run in runs) / count
    figures = []
    for i, (name, _) in enumerate(runs[0]):
        summaries = [run[i][1].summary for run in runs]
        best_in = sum(
            summary.total_average == min(result.summary.total_average for _, result in run)
            for summary, run in zip(summaries, runs)
        )
        figures.append(AcrossRuns(
            scheduler=name,
            runs=count,
            average_wait=sum(s.wait_average for s in summaries) / count,
            average_total=sum(s.total_average for s in summaries) / count,
            worst_wait=sum(s.wait_max for s in summaries) / count,
            worst_total=sum(s.total_max for s in summaries) / count,
            shortest_wait=min(s.wait_min for s in summaries),
            shortest_total=min(s.total_min for s in summaries),
            median_wait=sum(s.wait_median for s in summaries) / count,
            left_behind=sum(s.left_behind for s in summaries) / count,
            best_possible_average=best_possible,
            best_in=best_in,
        ))
    return figures


@dataclass(frozen=True)
class PairedTest:
    """A paired t-test of how much shorter the first scheduler's average total is than another's, run by run (#155)."""

    against: str
    runs: int
    gap: float  # the other's average total minus the first one's, averaged over the runs
    low: float  # 95% confidence interval for that gap
    high: float
    t: float
    p: float  # two-sided


def paired_tests(runs: list[list[tuple[str, SimulationResult]]]) -> list[PairedTest]:
    """The first scheduler against each other one; none with fewer than 2 runs."""
    count = len(runs)
    if count < 2:
        return []
    tests = []
    for i, (name, _) in enumerate(runs[0][1:], start=1):
        gaps = [run[i][1].summary.total_average - run[0][1].summary.total_average for run in runs]
        gap, error = statistics.fmean(gaps), statistics.stdev(gaps) / math.sqrt(count)
        t = gap / error if error else math.copysign(math.inf, gap) if gap else 0.0  # every gap the same
        margin = critical_t(count - 1) * error
        tests.append(PairedTest(name, count, gap, gap - margin, gap + margin, t, two_sided_p(t, count - 1)))
    return tests


def two_sided_p(t: float, df: int) -> float:
    """The chance of a t at least this far from 0 under Student's t with `df` degrees of freedom (Abramowitz and
    Stegun 26.7.3 and 26.7.4, exact for whole degrees of freedom; the standard library has no t distribution, D6)."""
    theta = math.atan(abs(t) / math.sqrt(df))
    cos2, term, series = math.cos(theta) ** 2, 1.0, 1.0
    for k in range(2 if df % 2 else 1, df - 1, 2):
        term *= cos2 * k / (k + 1)
        series += term
    if df % 2:
        inside = 2 / math.pi * (theta + (math.sin(theta) * math.cos(theta) * series if df > 1 else 0))
    else:
        inside = math.sin(theta) * series
    return max(0.0, 1 - inside)


def critical_t(df: int) -> float:
    """The t whose two-sided p is 0.05, for a 95% confidence interval: 2.262 for 9 degrees of freedom."""
    low, high = 0.0, 1000.0
    for _ in range(100):
        middle = (low + high) / 2
        low, high = (middle, high) if two_sided_p(middle, df) > 0.05 else (low, middle)
    return low
